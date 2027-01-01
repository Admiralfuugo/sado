"""Vaqtli vazifalar: yig'ish (15 daqiqa), har daqiqalik tekshiruv, statistika."""
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import func, select

from . import pipeline, store
from .collector import collect
from .db import Post, Session, current_channel, utcnow
from .telegram import publish, record_subscribers

log = logging.getLogger(__name__)
sched = AsyncIOScheduler(timezone="UTC")


def minutes(hm: str) -> int:
    h, m = str(hm).split(":")
    return int(h) * 60 + int(m)


def in_window(now: int, start: str, end: str) -> bool:
    a, b = minutes(start), minutes(end)
    return a <= now < b if a <= b else (now >= a or now < b)


def due(now: int, at: str, window: int = 30) -> bool:
    return 0 <= now - minutes(at) < window


async def for_each_channel(job, name: str) -> None:
    """Vazifani har bir faol kanal uchun alohida bajaradi: bittasidagi xato boshqalarni to'xtatmaydi."""
    for cid in await store.active_channels():
        token = current_channel.set(cid)
        try:
            await job()
        except Exception:
            log.exception("%s xatosi (kanal %s)", name, cid)
        finally:
            current_channel.reset(token)


async def collect_all() -> None:
    await for_each_channel(collect_cycle, "Yig'ish")


async def tick_all() -> None:
    await for_each_channel(tick, "Tick")


async def stats_all() -> None:
    await for_each_channel(record_subscribers, "Statistika")


async def collect_cycle() -> None:
    """Joriy kanal uchun yangilik yig'ish va post tayyorlash."""
    if await store.get("paused"):
        return
    try:
        await collect()
        await pipeline.process_new()
        await store.set_state("last_collect", utcnow().isoformat())
    except Exception:
        log.exception("Yig'ish siklida xato")


async def publish_next_news(s: dict) -> None:
    async with Session() as db:
        published = await db.scalar(
            select(func.count(Post.id)).where(
                Post.kind == "news", Post.status == "published",
                Post.published_at >= pipeline.local_day_start_utc(s),
            )
        )
        if (published or 0) >= int(s["posts_per_day"]):
            return
        last = await db.scalar(
            select(func.max(Post.published_at)).where(Post.kind == "news", Post.status == "published")
        )
        if last and utcnow() - last < timedelta(minutes=int(s["min_interval_min"])):
            return
        post_id = await db.scalar(
            select(Post.id).where(Post.kind == "news", Post.status == "approved")
            .order_by(Post.created_at.desc()).limit(1)
        )
    if post_id:
        await publish(post_id)


async def tick() -> None:
    try:
        s = await store.get_all()
        await pipeline.expire_old()
        if s["paused"]:
            return
        now = datetime.now(ZoneInfo(s["timezone"]))
        nm, today = now.hour * 60 + now.minute, now.date().isoformat()

        # Tasdiqlangan so'rovnoma va dayjestlar darhol chiqadi
        async with Session() as db:
            specials = (await db.scalars(
                select(Post.id).where(Post.kind.in_(["poll", "digest"]), Post.status == "approved")
            )).all()
        for pid in specials:
            await publish(pid)

        if in_window(nm, s["active_from"], s["active_to"]):
            await publish_next_news(s)

        if s["digest_enabled"] and due(nm, s["digest_time"]) \
                and await store.get_state("last_digest") != today:
            await store.set_state("last_digest", today)
            await pipeline.create_digest()

        if s["polls_enabled"]:
            for t in s["poll_times"] or []:
                key = f"{today} {t}"
                if due(nm, t) and await store.get_state(f"poll_{t}") != key:
                    await store.set_state(f"poll_{t}", key)
                    await pipeline.create_poll()
    except Exception:
        log.exception("Tick xatosi")


def start_scheduler() -> None:
    soon = datetime.now(timezone.utc) + timedelta(seconds=30)
    opts = dict(max_instances=1, coalesce=True)
    sched.add_job(collect_all, "interval", minutes=15, next_run_time=soon, id="collect", **opts)
    sched.add_job(tick_all, "interval", minutes=1, id="tick", **opts)
    sched.add_job(stats_all, "interval", minutes=10, next_run_time=soon, id="stats", **opts)
    sched.start()


def stop_scheduler() -> None:
    if sched.running:
        sched.shutdown(wait=False)
