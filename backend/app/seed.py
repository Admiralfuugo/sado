"""Tayyor manbalar katalogi: yangi kanal qo'shilganda tanlangan to'plamlar bir bosishda qo'shiladi."""
from sqlalchemy import func, select

from .db import Session, Source

CATALOG = {
    "uz": ("🗞 O'zbekiston yangiliklari", [
        ("Kun.uz", "https://kun.uz/news/rss"),
        ("Gazeta.uz", "https://www.gazeta.uz/oz/rss/"),
        ("Daryo.uz", "https://daryo.uz/feed"),
        ("BBC O'zbek", "https://feeds.bbci.co.uk/uzbek/rss.xml"),
    ]),
    "world": ("🌍 Dunyo", [
        ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ]),
    "business": ("💰 Iqtisod", [
        ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ]),
    "tech": ("💻 Texnologiya", [
        ("BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
        ("The Verge", "https://www.theverge.com/rss/index.xml"),
    ]),
    "sport": ("🏆 Sport", [
        ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml"),
    ]),
}
DEFAULT_GROUPS = ["uz", "world"]


def catalog() -> list[dict]:
    return [{"key": k, "title": t, "sources": [n for n, _ in items]} for k, (t, items) in CATALOG.items()]


async def seed_sources(groups: list[str] | None = None) -> None:
    """Joriy kanalga tanlangan to'plamlardagi manbalar (kanalda manba bo'lmasa)."""
    async with Session() as s:
        if await s.scalar(select(func.count(Source.id))):
            return
        seen = set()
        for g in groups if groups is not None else DEFAULT_GROUPS:
            for name, url in CATALOG.get(g, ("", []))[1]:
                if url not in seen:
                    seen.add(url)
                    s.add(Source(name=name, url=url, enabled=True))
        await s.commit()
