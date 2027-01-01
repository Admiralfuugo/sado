"""Platforma egasi (superadmin) uchun: foydalanuvchilar, kanallar, xatolar va bloklash."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select

from . import store
from .api import require_user
from .db import Channel, Post, Session, Source, User, utcnow
from .telegram import manager_for

router = APIRouter(prefix="/api/admin")


async def require_superadmin(u: User = Depends(require_user)) -> User:
    if not u.is_superadmin:
        raise HTTPException(403, "Faqat platforma administratori uchun")
    return u


@router.get("/overview")
async def overview(_: User = Depends(require_superadmin)):
    """Hamma foydalanuvchilar, ularning kanallari va muammolari."""
    week = utcnow() - timedelta(days=7)
    day = utcnow() - timedelta(days=1)
    async with Session() as s:
        users = (await s.scalars(select(User).order_by(User.id))).all()
        channels = (await s.scalars(select(Channel).order_by(Channel.id))).all()
        published = dict((await s.execute(
            select(Post.channel_id, func.count(Post.id))
            .where(Post.status == "published", Post.published_at >= week).group_by(Post.channel_id))).all())
        failed = dict((await s.execute(
            select(Post.channel_id, func.count(Post.id))
            .where(Post.status == "failed", Post.created_at >= day).group_by(Post.channel_id))).all())
        bad_sources = dict((await s.execute(
            select(Source.channel_id, func.count(Source.id))
            .where(Source.enabled.is_(True), Source.last_error.is_not(None)).group_by(Source.channel_id))).all())
        last_error = {}
        for cid, err in (await s.execute(
                select(Post.channel_id, Post.error).where(Post.status == "failed", Post.created_at >= day)
                .order_by(Post.id))).all():
            last_error[cid] = err
    out = []
    for u in users:
        st = store.merge(u, None)
        m = manager_for(u.id)
        problems = []
        if not st["bot_token"]:
            problems.append("Bot ulanmagan")
        elif m.error:
            problems.append(m.error)
        if not (st["gemini_api_key"] if st["text_provider"] == "gemini" else st["anthropic_api_key"]):
            problems.append("AI kaliti yo'q")
        if st["bot_token"] and not st["admin_chat_id"]:
            problems.append("Telegram ulanmagan")
        chans = []
        for c in (c for c in channels if c.user_id == u.id):
            cs = c.settings or {}
            cp = []
            if failed.get(c.id):
                cp.append(f"Kecha-bugun {failed[c.id]} ta post chiqmadi: {(last_error.get(c.id) or '')[:160]}")
            if bad_sources.get(c.id):
                cp.append(f"{bad_sources[c.id]} ta manba ishlamayapti")
            chans.append({"id": c.id, "name": cs.get("channel_name") or f"Kanal {c.id}",
                          "channel_id": cs.get("channel_id", ""), "active": c.active, "paused": bool(cs.get("paused")),
                          "published_7d": published.get(c.id, 0), "problems": cp})
        out.append({"id": u.id, "login": u.login, "name": u.name, "superadmin": u.is_superadmin,
                    "blocked": u.blocked, "created_at": u.created_at.isoformat() + "Z",
                    "bot": m.username, "problems": problems, "channels": chans})
    return {
        "totals": {"users": len(users), "channels": len(channels),
                   "active_channels": sum(1 for c in channels if c.active),
                   "published_7d": sum(published.values()),
                   "with_problems": sum(1 for x in out if x["problems"] or any(c["problems"] for c in x["channels"]))},
        "users": out,
    }


@router.post("/users/{uid}/block")
async def block(uid: int, blocked: bool = True, me: User = Depends(require_superadmin)):
    """Bloklangan foydalanuvchi kira olmaydi, boti va kanallari to'xtaydi. Ma'lumotlari o'chmaydi."""
    if uid == me.id:
        raise HTTPException(400, "O'zingizni bloklay olmaysiz")
    async with Session() as s:
        u = await s.get(User, uid)
        if not u:
            raise HTTPException(404)
        if u.is_superadmin:
            raise HTTPException(400, "Administratorni bloklab bo'lmaydi")
        u.blocked = blocked
        await s.commit()
    m = manager_for(uid)
    if blocked:
        await m.stop()
    else:
        await m.start()
    return {"ok": True, "blocked": blocked}
