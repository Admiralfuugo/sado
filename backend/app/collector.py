"""RSS manbalardan yangiliklarni yig'ish va takrorlarni olib tashlash."""
import calendar
import difflib
import html
import logging
import re
from datetime import datetime, timedelta

import feedparser
import httpx
from sqlalchemy import select

from .db import News, Session, Source, utcnow

log = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (compatible; NewsChannelBot/1.0)"}


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def entry_image(e) -> str | None:
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key) or []:
            if m.get("url"):
                return m["url"]
    for enc in e.get("enclosures") or []:
        if str(enc.get("type", "")).startswith("image") and enc.get("href"):
            return enc["href"]
    return None


def entry_time(e) -> datetime | None:
    t = e.get("published_parsed") or e.get("updated_parsed")
    return datetime.utcfromtimestamp(calendar.timegm(t)) if t else None


async def fetch_feed(client: httpx.AsyncClient, url: str):
    r = await client.get(url)
    r.raise_for_status()
    return feedparser.parse(r.content)


async def collect() -> int:
    added = 0
    since = utcnow() - timedelta(hours=24)
    async with Session() as s:
        sources = (await s.scalars(select(Source).where(Source.enabled.is_(True)))).all()
        recent = [
            t.lower()
            for t in (
                await s.scalars(select(News.title).order_by(News.id.desc()).limit(400))
            ).all()
        ]
        async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=UA) as client:
            for src in sources:
                try:
                    feed = await fetch_feed(client, src.url)
                    src.last_error = None
                except Exception as exc:  # manba ishlamasa, boshqalari davom etadi
                    log.warning("RSS xato %s: %s", src.url, exc)
                    src.last_error = str(exc)[:500]
                    continue
                for e in feed.entries[:25]:
                    url = (e.get("link") or "").strip()
                    title = clean(e.get("title", ""))[:500]
                    if not url or not title:
                        continue
                    ts = entry_time(e)
                    if ts and ts < since:
                        continue
                    if await s.scalar(select(News.id).where(News.url == url)):
                        continue
                    low = title.lower()
                    if any(difflib.SequenceMatcher(None, low, t).ratio() > 0.8 for t in recent):
                        continue
                    s.add(
                        News(
                            source_id=src.id,
                            source_name=src.name,
                            url=url[:1000],
                            title=title,
                            summary=clean(e.get("summary", ""))[:1500],
                            image_url=(entry_image(e) or None),
                        )
                    )
                    recent.append(low)
                    added += 1
        await s.commit()
    log.info("Yig'ildi: %d ta yangi yangilik", added)
    return added
