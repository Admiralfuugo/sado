"""Yangilikdan tayyor postgacha: baholash, qayta yozish, rasm, so'rovnoma, dayjest."""
import asyncio
import html
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import trafilatura
from sqlalchemy import and_, func, or_, select, update

from . import ai_writer, images, store
from .db import News, Post, Session, utcnow

log = logging.getLogger(__name__)


ISEND = "isend:"  # admin botga tashlagan postlar News.url'da shu belgi bilan turadi


def is_isend(news: News | None) -> bool:
    return bool(news) and news.url.startswith(ISEND)


def original_photo(news_id: int | None):
    """Isend bilan kelgan asl rasm (joriy kanal papkasida; eski postlarda umumiy papkada)."""
    old = images.MEDIA_DIR / f"orig_{news_id}.img"
    if old.exists():
        return old
    return images.MEDIA_DIR / f"c{store.need_channel()}" / f"orig_{news_id}.img"


def esc(x: str) -> str:
    return html.escape(x or "", quote=False)


def full_url(link: str) -> str:
    link = str(link or "").strip()
    return link if not link or re.match(r"https?://", link) else "https://" + link.removeprefix("//")


def channel_url(s: dict) -> str:
    if s["channel_link"]:
        return full_url(s["channel_link"])
    cid = str(s["channel_id"])
    return f"https://t.me/{cid[1:]}" if cid.startswith("@") else ""


def signature(s: dict) -> str:
    link = channel_url(s)
    name = esc(s["channel_name"])
    insta = full_url(s.get("instagram_link"))
    if insta:
        tg = f'<a href="{html.escape(link)}">Telegram</a>' if link else name
        return f'✈️ {tg} | 📸 <a href="{html.escape(insta)}">Instagram</a>'
    return f'👉 <a href="{html.escape(link)}">{name}</a>' if link else f"👉 {name}"


def message_link(s: dict, message_id: int) -> str:
    cid = str(s["channel_id"])
    if cid.startswith("@"):
        return f"https://t.me/{cid[1:]}/{message_id}"
    if cid.startswith("-100"):
        return f"https://t.me/c/{cid[4:]}/{message_id}"
    return ""


def local_day_start_utc(s: dict) -> datetime:
    tz = ZoneInfo(s["timezone"])
    start = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def format_news(d: dict, s: dict) -> str:
    title = esc(str(d.get("title", "")).strip())[:150]
    body = str(d.get("body", "")).strip()
    if len(body) > 650:
        body = body[:640].rsplit(" ", 1)[0] + "…"
    tags = []
    for t in d.get("hashtags") or []:
        t = re.sub(r"\W", "", str(t))
        if t and t.lower() not in {"yangiliklar", "yangilik", "news", *(x.lower() for x in tags)}:
            tags.append(t)
    tags = " ".join("#" + t for t in tags[:2])
    parts = [f"<b>{title}</b>", esc(body)]
    if tags:
        parts.append(tags)
    parts.append(signature(s))
    return "\n\n".join(parts)


async def article_text(news: News) -> str:
    if is_isend(news):
        return news.summary
    def _fetch():
        try:
            raw = trafilatura.fetch_url(news.url)
            return trafilatura.extract(raw) if raw else None
        except Exception:
            return None

    text = await asyncio.to_thread(_fetch)
    return (text or news.summary or news.title)[:5000]


async def initial_status() -> str:
    return "approved" if await store.get("mode") == "auto" else "pending"


async def after_create(post: Post) -> None:
    if post.status == "pending":
        from .telegram import send_preview

        await send_preview(post.id)


# ---------------- Yangiliklar ----------------

def isend_ids():
    return select(News.id).where(News.url.startswith(ISEND))


async def score_new() -> None:
    async with Session() as s:
        cutoff = utcnow() - timedelta(hours=24)
        await s.execute(
            update(News).where(News.status == "new", News.created_at < cutoff).values(status="skipped")
        )
        items = (
            await s.scalars(
                select(News).where(News.status == "new").order_by(News.id.desc()).limit(40)
            )
        ).all()
        if not items:
            await s.commit()
            return
        scores = await ai_writer.score_titles([(n.id, n.title) for n in items])
        for n in items:
            n.score = scores.get(n.id, 0)
            n.status = "scored"
        await s.commit()


async def process_new() -> int:
    """Yangi yangiliklarni baholaydi va eng yaxshilaridan post tayyorlaydi."""
    s = await store.get_all()
    await score_new()
    async with Session() as db:
        created_today = await db.scalar(
            select(func.count(Post.id)).where(
                Post.kind == "news", Post.created_at >= local_day_start_utc(s),
                or_(Post.news_id.is_(None), Post.news_id.not_in(isend_ids())),  # Isend avtomatik limitni yemaydi
            )
        )
        cap = int(s["posts_per_day"]) * (2 if s["mode"] == "approval" else 1) + 2
        room = min(3, cap - (created_today or 0))
        if room <= 0:
            return 0
        candidates = (
            await db.scalars(
                select(News)
                .where(
                    News.status == "scored",
                    News.score >= int(s["min_score"]),
                    News.created_at >= utcnow() - timedelta(hours=12),
                )
                .order_by(News.score.desc(), News.id.desc())
                .limit(room)
            )
        ).all()
    made = 0
    for n in candidates:
        try:
            await create_post_from_news(n.id)
            made += 1
        except Exception as exc:
            log.exception("Post yaratishda xato (news %s): %s", n.id, exc)
    return made


async def create_post_from_news(news_id: int) -> int:
    s = await store.get_all()
    async with Session() as db:
        news = await db.get(News, news_id)
        news.status = "used"
        await db.commit()
    text = await article_text(news)
    d = await ai_writer.write_post(news.title, text, news.source_name)
    if not str(d.get("title", "")).strip() or not str(d.get("body", "")).strip():
        raise ValueError("AI to'liq matn qaytarmadi")
    image = await images.build_image(
        str(d.get("image_prompt", "")), news.image_url, None if is_isend(news) else news.url,
        str(d.get("title", ""))
    )
    async with Session() as db:
        post = Post(
            news_id=news.id,
            kind="news",
            title=str(d.get("title", ""))[:300],
            text=format_news(d, s),
            image_file=image,
            image_prompt=str(d.get("image_prompt", "")),
            status="pending" if is_isend(news) else await initial_status(),
        )
        db.add(post)
        await db.commit()
    await after_create(post)
    return post.id


async def create_isend(key: str, text: str, photo: bytes | None) -> int | None:
    """Admin botga tashlagan postdan kanal uslubidagi yangi post. Takror kelgan xabar uchun None."""
    text = text.strip()
    if re.fullmatch(r"https?://\S+", text):  # faqat havola — maqolaning o'zini o'qiymiz
        raw = await asyncio.to_thread(trafilatura.fetch_url, text)
        text = (await asyncio.to_thread(trafilatura.extract, raw) if raw else None) or ""
        if not text:
            raise ValueError("Havoladagi matnni o'qib bo'lmadi. Post matnini yuboring")
    if len(text) < 30:
        raise ValueError("Matn juda qisqa. To'liqroq matn yuboring")
    async with Session() as db:
        if await db.scalar(select(News.id).where(News.url == ISEND + key)):
            return None
        news = News(url=ISEND + key, source_name="Isend", title=text.splitlines()[0][:300],
                    summary=text[:5000], status="used")
        db.add(news)
        await db.commit()
    if photo:
        images.folder()
        original_photo(news.id).write_bytes(photo)
    try:
        return await create_post_from_news(news.id)
    except Exception:
        async with Session() as db:  # post chiqmadi — yarim yozuv qolmasin
            await db.delete(await db.get(News, news.id))
            await db.commit()
        original_photo(news.id).unlink(missing_ok=True)
        raise


async def use_original_photo(post_id: int) -> None:
    """AI kartochka o'rniga botga tashlangan asl rasm (logo bilan)."""
    async with Session() as db:
        post = await db.get(Post, post_id)
        path = original_photo(post.news_id) if post else None
        if not path or not path.exists():
            raise ValueError("Bu post bilan rasm yuborilmagan")
        name = await images.save_upload(path.read_bytes(), True)
        p = Path(name)
        post.image_file = (p.parent / ("asl_" + p.name)).as_posix()
        (images.MEDIA_DIR / name).rename(images.MEDIA_DIR / post.image_file)
        await db.commit()


def headline(post: Post) -> str:
    """Post matnidagi sarlavha (tahrirlangan bo'lishi mumkin), bo'lmasa saqlangani."""
    m = re.search(r"<b>(.+?)</b>", post.text or "", re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))) if m else post.title


async def regenerate_text(post_id: int) -> None:
    s = await store.get_all()
    async with Session() as db:
        post = await db.get(Post, post_id)
        news = await db.get(News, post.news_id) if post and post.news_id else None
        if not news:
            raise ValueError("Bu post yangilikka bog'lanmagan")
        d = await ai_writer.write_post(news.title, await article_text(news), news.source_name)
        post.title = str(d.get("title", ""))[:300]
        post.text = format_news(d, s)
        post.image_prompt = str(d.get("image_prompt", "")) or post.image_prompt
        await db.commit()
    own = Path(post.image_file or "").name.startswith("asl_")  # asl rasm tanlangan bo'lsa, almashtirmaymiz
    if s["images_enabled"] and s["image_provider"] == "card" and not own:
        await regenerate_image(post_id, keep_background=True)  # sarlavha o'zgardi, fon o'sha qoladi


async def regenerate_image(post_id: int, keep_background: bool = False) -> None:
    async with Session() as db:
        post = await db.get(Post, post_id)
        news = await db.get(News, post.news_id) if post.news_id else None
    background = images.saved_background(post.image_file) if keep_background else None
    prompt = post.image_prompt
    if not keep_background:
        try:  # hozirgi matn mazmunidan yangi sahna
            plain = html.unescape(re.sub(r"<[^>]+>", "", post.text))
            prompt = await ai_writer.image_prompt_for(plain) or prompt
        except Exception as exc:
            log.warning("Rasm tavsifi yangilanmadi: %s", exc)
    image = await images.build_image(
        prompt, news.image_url if news else None, news.url if news and not is_isend(news) else None, headline(post), background
    )
    async with Session() as db:  # rasm chizilguncha post o'zgargan bo'lishi mumkin
        post = await db.get(Post, post_id)
        if post:
            post.image_file, post.image_prompt = image, prompt
            await db.commit()


# ---------------- Qo'lda yaratilgan post ----------------

def rich(text: str) -> str:
    """Oddiy matn -> xavfsiz Telegram HTML: **qalin** va [matn](https://havola)."""
    t = html.escape(text.strip(), quote=True).replace("&#x27;", "'")
    t = re.sub(r"\[([^\[\]\n]+)\]\((https?://[^\s()]+)\)", r'<a href="\2">\1</a>', t)
    return re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", t)


def visible_length(text: str) -> int:
    """Telegram limiti teglarsiz matnning UTF-16 uzunligi bo'yicha hisoblanadi."""
    return len(html.unescape(re.sub(r"<[^>]+>", "", text)).encode("utf-16-le")) // 2


async def create_manual_post(title: str, body: str, with_signature: bool, image_file: str | None,
                             queue: bool) -> int:
    s = await store.get_all()
    text = manual_text(title, body, with_signature, s)
    async with Session() as db:
        post = Post(kind="news", title=(title.strip() or body.strip())[:300], text=text,
                    image_file=image_file, status="approved" if queue else "pending")
        db.add(post)
        await db.commit()
    return post.id


def manual_text(title: str, body: str, with_signature: bool, s: dict) -> str:
    parts = [f"<b>{esc(title.strip())}</b>" if title.strip() else "", rich(body),
             signature(s) if with_signature else ""]
    return "\n\n".join(p for p in parts if p)


# ---------------- So'rovnoma va dayjest ----------------

async def create_poll() -> int | None:
    s = await store.get_all()
    async with Session() as db:
        titles = (
            await db.scalars(
                select(Post.title)
                .where(Post.kind == "news", Post.created_at >= local_day_start_utc(s))
                .order_by(Post.id.desc())
                .limit(10)
            )
        ).all()
        if len(titles) < 2:
            titles = (
                await db.scalars(
                    select(News.title).where(News.score >= 6).order_by(News.id.desc()).limit(10)
                )
            ).all()
    if not titles:
        return None
    d = await ai_writer.make_poll(list(titles))
    async with Session() as db:
        post = Post(kind="poll", title=d["question"][:300], text=esc(d["question"]), poll=d,
                    status=await initial_status())
        db.add(post)
        await db.commit()
    await after_create(post)
    return post.id


async def create_digest() -> int | None:
    s = await store.get_all()
    async with Session() as db:
        rows = (
            await db.execute(
                select(Post.title, Post.message_id, News.score)
                .join(News, News.id == Post.news_id, isouter=True)
                .where(
                    Post.kind == "news",
                    Post.status == "published",
                    Post.published_at >= local_day_start_utc(s),
                )
                .order_by(News.score.desc().nulls_last(), Post.published_at.desc())
                .limit(5)
            )
        ).all()
    if len(rows) < 3:
        log.info("Dayjest uchun yangilik yetarli emas (%d)", len(rows))
        return None
    lines = []
    for i, (title, mid, _score) in enumerate(rows, 1):
        link = message_link(s, mid) if mid else ""
        t = esc(title)
        lines.append(f'{i}. <a href="{html.escape(link)}">{t}</a>' if link else f"{i}. {t}")
    text = (
        f"📰 <b>Kun dayjesti — {esc(s['channel_name'])}</b>\n\n"
        "Bugunning eng muhim yangiliklari:\n\n" + "\n".join(lines) + "\n\n" + signature(s)
    )
    async with Session() as db:
        post = Post(kind="digest", title="Kun dayjesti", text=text, status=await initial_status())
        db.add(post)
        await db.commit()
    await after_create(post)
    return post.id


async def set_status(post_id: int, status: str) -> None:
    async with Session() as db:
        post = await db.get(Post, post_id)
        if post and post.status != "published":
            post.status = status
            await db.commit()


async def expire_old() -> None:
    async with Session() as db:
        await db.execute(
            update(Post)
            .where(
                Post.status.in_(["pending", "approved"]),
                # Qo'lda yozilgan va Isend postlari eskirmaydi
                or_(Post.kind != "news", and_(Post.news_id.is_not(None), Post.news_id.not_in(isend_ids()))),
                Post.created_at < utcnow() - timedelta(hours=12),
            )
            .values(status="expired")
        )
        await db.commit()
