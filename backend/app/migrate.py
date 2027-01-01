"""Eski bitta kanalli bazani ko'p foydalanuvchili tuzilishga o'tkazadi (bir marta).

Eski ma'lumotlar 1-foydalanuvchi va uning 1-kanaliga yoziladi: login va parol, sozlamalar,
manbalar, yangiliklar, postlar, statistika va logo.
"""
import logging
import shutil

from sqlalchemy import inspect, text

from .config import ADMIN_PASSWORD, ADMIN_USERNAME, LOGO_PATH

log = logging.getLogger(__name__)
TABLES = {
    "sources": "id, name, url, enabled, last_error",
    "news": "id, source_id, source_name, url, title, summary, image_url, score, status, created_at",
    "posts": "id, news_id, kind, title, text, image_file, image_prompt, poll, status, created_at, "
             "published_at, message_id, error",
    "stats": "id, ts, subscribers",
}


def _needs(conn) -> bool:
    insp = inspect(conn)
    return insp.has_table("posts") and "channel_id" not in {c["name"] for c in insp.get_columns("posts")}


async def bootstrap() -> None:
    """Yangi o'rnatish: foydalanuvchi yo'q bo'lsa, .env'dagi login/parol bilan bosh admin va 1-kanal."""
    from sqlalchemy import func, select

    from . import store
    from .db import Channel, Session, User, current_channel
    from .seed import seed_sources

    async with Session() as s:
        if await s.scalar(select(func.count(User.id))) or not ADMIN_PASSWORD:
            return
        u = User(login=ADMIN_USERNAME, name=ADMIN_USERNAME, is_superadmin=True,
                 password_hash=store.hash_password(ADMIN_PASSWORD), settings={})
        s.add(u)
        await s.flush()
        c = Channel(user_id=u.id, settings={})
        s.add(c)
        await s.commit()
    token = current_channel.set(c.id)
    try:
        await seed_sources()
    finally:
        current_channel.reset(token)


async def migrate(engine) -> None:
    async with engine.connect() as conn:
        if not await conn.run_sync(_needs):
            return
    if engine.dialect.name != "sqlite":
        raise RuntimeError("Eski bazani ko'chirish faqat SQLite uchun yozilgan")
    db_file = engine.url.database
    if db_file:
        shutil.copy(db_file, db_file + ".oldin_kop_kanal")
    log.warning("Baza ko'p kanalli tuzilishga o'tkazilmoqda")

    from . import store
    from .db import Base

    async with engine.begin() as conn:
        await conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        for t in TABLES:
            for (name,) in (await conn.exec_driver_sql(
                    f"SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='{t}' AND sql IS NOT NULL")).all():
                await conn.exec_driver_sql(f'DROP INDEX "{name}"')
            await conn.exec_driver_sql(f'ALTER TABLE "{t}" RENAME TO "old_{t}"')
        await conn.run_sync(Base.metadata.create_all)

        rows = dict((await conn.exec_driver_sql("SELECT key, value FROM settings")).all())
        import json

        old = {k: json.loads(v) if isinstance(v, str) else v for k, v in rows.items()}
        login = old.get("_admin_user") or ADMIN_USERNAME
        pw_hash = old.get("_admin_hash") or (store.hash_password(ADMIN_PASSWORD) if ADMIN_PASSWORD else "")
        user_set = {k: v for k, v in old.items() if k in store.USER_KEYS}
        chan_set = {k: v for k, v in old.items() if k in store.CHANNEL_KEYS}
        await conn.execute(
            text("INSERT INTO users (id, login, name, password_hash, is_superadmin, blocked, settings, created_at) "
                 "VALUES (1, :l, :n, :p, 1, 0, :s, CURRENT_TIMESTAMP)"),
            {"l": login, "n": chan_set.get("channel_name") or login, "p": pw_hash,
             "s": json.dumps(store.encrypt_all(user_set))})
        await conn.execute(
            text("INSERT INTO channels (id, user_id, settings, active, created_at) "
                 "VALUES (1, 1, :s, 1, CURRENT_TIMESTAMP)"), {"s": json.dumps(chan_set)})
        for t, cols in TABLES.items():
            await conn.exec_driver_sql(f'INSERT INTO "{t}" ({cols}, channel_id) SELECT {cols}, 1 FROM "old_{t}"')
            await conn.exec_driver_sql(f'DROP TABLE "old_{t}"')
        # Holat kalitlari kanalga bog'lanadi, sozlamalar esa endi foydalanuvchi va kanal ichida
        await conn.exec_driver_sql("DELETE FROM settings WHERE key NOT LIKE '\\_%' ESCAPE '\\'")
        await conn.exec_driver_sql("DELETE FROM settings WHERE key IN ('_admin_user', '_admin_hash')")
        await conn.exec_driver_sql("UPDATE settings SET key = '_c1:' || substr(key, 2)")
        await conn.exec_driver_sql("PRAGMA foreign_keys=ON")

    if LOGO_PATH.exists():
        dst = store.logo_path(1)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(LOGO_PATH, dst)
    log.warning("Ko'chirish tugadi. Eski baza nusxasi: %s.oldin_kop_kanal", db_file)
