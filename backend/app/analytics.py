"""Obunachilar o'sishi va postdan keyingi o'zgarishlar hisobi."""
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from . import pipeline, store
from .db import Post, Session, Stat, utcnow

# davr -> (uzunligi, grafikdagi nuqtalar oralig'i)
RANGES = {
    "24h": (timedelta(hours=24), timedelta(minutes=10)),
    "7d": (timedelta(days=7), timedelta(hours=1)),
    "30d": (timedelta(days=30), timedelta(hours=6)),
}
OFFSETS = {"h1": timedelta(hours=1), "h6": timedelta(hours=6), "h24": timedelta(hours=24)}
TOLERANCE = timedelta(minutes=15)  # o'lchov kerakli vaqtdan shuncha eski bo'lishi mumkin


def iso(ts: datetime) -> str:
    return ts.isoformat(timespec="seconds") + "Z"


class Series:
    def __init__(self, rows: list[tuple[datetime, int]]):
        self.ts = [r[0] for r in rows]
        self.val = [r[1] for r in rows]

    def at(self, when: datetime, tolerance: timedelta = TOLERANCE) -> int | None:
        """`when` paytidagi (undan oldingi eng yaqin) o'lchov; juda eski bo'lsa None."""
        i = bisect_right(self.ts, when) - 1
        return self.val[i] if i >= 0 and when - self.ts[i] <= tolerance else None


def change(series: Series, now: datetime, span: timedelta) -> dict | None:
    """Davr ichidagi o'zgarish. O'lchovlar davrdan qisqa bo'lsa, birinchi o'lchovdan hisoblanadi."""
    if len(series.ts) < 2:
        return None
    base, start = series.at(now - span), now - span
    full = base is not None
    if not full:
        i = bisect_right(series.ts, now - span)
        if i >= len(series.ts) - 1:
            return None
        base, start = series.val[i], series.ts[i]
    return {"delta": series.val[-1] - base, "percent": round((series.val[-1] - base) * 100 / base, 2) if base else 0,
            "since": iso(start), "full": full}


def daily_change(series: Series, tz: ZoneInfo, first_day) -> list[dict]:
    """Har kunlik sof o'zgarish: kun oxiri minus oldingi kun oxiri (birinchi kunda — kun boshi)."""
    days: dict = {}
    for ts, v in zip(series.ts, series.val):
        d = ts.replace(tzinfo=timezone.utc).astimezone(tz).date()
        days.setdefault(d, [v, v])[1] = v
    out, prev = [], None
    for d, (first, last) in sorted(days.items()):
        if d >= first_day:
            out.append({"date": d.isoformat(), "delta": last - (first if prev is None else prev)})
        prev = last
    return out


async def build(range_key: str) -> dict:
    span, bucket = RANGES[range_key]
    now = utcnow()
    since = now - span
    tz = ZoneInfo(await store.get("timezone"))
    s = await store.get_all()
    async with Session() as db:
        # 7 kunlik ko'rsatkich har doim kerak; kun chegarasi uchun 1 kun zaxira
        rows = (await db.execute(
            select(Stat.ts, Stat.subscribers)
            .where(Stat.ts >= now - max(span, timedelta(days=7)) - timedelta(days=1)).order_by(Stat.ts)
        )).all()
        posts = (await db.execute(
            select(Post.id, Post.kind, Post.title, Post.published_at, Post.message_id)
            .where(Post.status == "published", Post.published_at >= since)
            .order_by(Post.published_at.desc())
        )).all()
        by_status = dict((await db.execute(
            select(Post.status, func.count(Post.id)).group_by(Post.status)
        )).all())
    series = Series([(r[0], r[1]) for r in rows])

    buckets: dict[int, tuple[datetime, int]] = {}
    for ts, v in zip(series.ts, series.val):
        if ts >= since:
            buckets[int(ts.replace(tzinfo=timezone.utc).timestamp() // bucket.total_seconds())] = (ts, v)

    impact = []
    for p in posts:
        before = series.at(p.published_at)
        item = {"id": p.id, "kind": p.kind, "title": p.title, "published_at": iso(p.published_at),
                "link": pipeline.message_link(s, p.message_id) if p.message_id else "", "before": before,
                "now": series.val[-1] - before if before is not None and series.ts[-1] > p.published_at else None}
        for key, off in OFFSETS.items():
            after = series.at(p.published_at + off) if p.published_at + off <= now else None
            # waiting — vaqti hali kelmagan; none — o'sha paytda o'lchov bo'lmagan
            item[key] = {"delta": after - before if None not in (after, before) else None,
                         "state": "waiting" if p.published_at + off > now else "done"}
        impact.append(item)

    per_day: dict[str, dict] = defaultdict(lambda: {"news": 0, "poll": 0, "digest": 0})
    for p in posts:
        per_day[p.published_at.replace(tzinfo=timezone.utc).astimezone(tz).date().isoformat()][p.kind] += 1

    first_day = since.replace(tzinfo=timezone.utc).astimezone(tz).date()
    return {
        "range": range_key,
        "current": series.val[-1] if series.val else None,
        "updated_at": iso(series.ts[-1]) if series.ts else None,
        "change_24h": change(series, now, timedelta(hours=24)),
        "change_7d": change(series, now, timedelta(days=7)),
        "series": [{"t": iso(ts), "v": v} for ts, v in buckets.values()],
        "daily": daily_change(series, tz, first_day),
        "impact": impact,
        "posts_per_day": [{"date": d, **v} for d, v in sorted(per_day.items())],
        "posts_total": len(posts),
        "by_status": by_status,
    }
