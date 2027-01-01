"""Ro'yxatdan o'tish, parolni tiklash, sozlash ustasi va kanal qo'shish."""
import asyncio
import os
import re
import secrets
import time

import httpx
from aiogram import Bot
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from . import store
from .api import channel_dict, find_user, make_token, require_user
from .db import Channel, Session, User, current_channel
from .seed import catalog, seed_sources
from .telegram import link_codes, manager_for, user_channels

router = APIRouter(prefix="/api")
SIGNUP_OPEN = os.getenv("ALLOW_SIGNUP", "1") != "0"
LOGIN_RE = r"[A-Za-z0-9_.@+-]{3,120}"


# ---------------- Ro'yxatdan o'tish ----------------

class RegisterIn(BaseModel):
    name: str
    login: str
    password: str


@router.post("/register")
async def register(body: RegisterIn):
    if not SIGNUP_OPEN:
        raise HTTPException(403, "Ro'yxatdan o'tish hozircha yopiq")
    login, name = body.login.strip(), body.name.strip()
    if not re.fullmatch(LOGIN_RE, login):
        raise HTTPException(400, "Email yoki login 3-120 belgi: lotin harflari, raqam, @ . _ -")
    if not name:
        raise HTTPException(400, "Ismingizni yozing")
    if len(body.password) < 8:
        raise HTTPException(400, "Parol kamida 8 belgidan iborat bo'lsin")
    if await find_user(login):
        await asyncio.sleep(1)
        raise HTTPException(400, "Bu email yoki login band. Kirish sahifasidan foydalaning")
    async with Session() as s:
        u = User(login=login, name=name[:120], password_hash=store.hash_password(body.password), settings={})
        s.add(u)
        await s.commit()
    return {"token": make_token(u)}


# ---------------- Parolni tiklash (Telegram bot orqali) ----------------

reset_codes: dict[int, tuple[str, float, int]] = {}  # foydalanuvchi -> (kod, muddati, urinishlar)


class ResetStart(BaseModel):
    login: str


@router.post("/reset/start")
async def reset_start(body: ResetStart):
    """Kodni foydalanuvchining o'z botiga yuboradi. Login bor-yo'qligini oshkor qilmaymiz."""
    await asyncio.sleep(1)
    msg = "Agar bu login bot bilan bog'langan bo'lsa, botingizga 6 xonali kod yuborildi"
    u = await find_user(body.login)
    if not u or u.blocked:
        return {"message": msg}
    s = await store.user_settings(u.id)
    m = manager_for(u.id)
    if not m.bot or not s["admin_chat_id"]:
        return {"message": msg}
    code = f"{secrets.randbelow(10**6):06d}"
    reset_codes[u.id] = (code, time.time() + 900, 0)
    try:
        await m.bot.send_message(s["admin_chat_id"], f"🔐 Parolni tiklash kodi: <code>{code}</code>\n15 daqiqa amal qiladi. "
                                 "Siz so'ramagan bo'lsangiz, bu xabarga e'tibor bermang.")
    except Exception:
        pass
    return {"message": msg}


class ResetFinish(BaseModel):
    login: str
    code: str
    password: str


@router.post("/reset/finish")
async def reset_finish(body: ResetFinish):
    await asyncio.sleep(1)
    u = await find_user(body.login)
    item = reset_codes.get(u.id) if u else None
    if not item or time.time() > item[1] or item[2] >= 5:
        raise HTTPException(400, "Kod noto'g'ri yoki eskirgan. Yangi kod so'rang")
    if not secrets.compare_digest(body.code.strip(), item[0]):
        reset_codes[u.id] = (item[0], item[1], item[2] + 1)
        raise HTTPException(400, "Kod noto'g'ri")
    if len(body.password) < 8:
        raise HTTPException(400, "Parol kamida 8 belgidan iborat bo'lsin")
    reset_codes.pop(u.id, None)
    async with Session() as s:
        user = await s.get(User, u.id)
        user.password_hash = store.hash_password(body.password)
        await s.commit()
    return {"token": make_token(user)}


# ---------------- Sozlash ustasi ----------------

@router.get("/setup")
async def setup_state(u: User = Depends(require_user)):
    s = await store.user_settings(u.id)
    m = manager_for(u.id)
    return {
        "name": u.name,
        "bot": {"ok": bool(m.bot), "username": m.username, "error": m.error if s["bot_token"] else None},
        "ai": bool(s["gemini_api_key"] if s["text_provider"] == "gemini" else s["anthropic_api_key"]),
        "admin": bool(s["admin_chat_id"]),
        "channels": len(await user_channels(u.id)),
    }


class TokenIn(BaseModel):
    token: str


@router.post("/setup/bot")
async def setup_bot(body: TokenIn, u: User = Depends(require_user)):
    token = body.token.strip()
    if not re.fullmatch(r"\d{5,15}:[A-Za-z0-9_-]{30,50}", token):
        raise HTTPException(400, "Token ko'rinishi noto'g'ri. BotFather bergan tokenni to'liq nusxalang")
    bot = Bot(token)
    try:
        me = await bot.get_me()
    except Exception:
        raise HTTPException(400, "Telegram bu tokenni qabul qilmadi. Tokenni tekshiring")
    finally:
        await bot.session.close()
    async with Session() as s:  # bitta botni ikki foydalanuvchi ishlata olmaydi
        for other in (await s.scalars(select(User).where(User.id != u.id))).all():
            if store.decrypt((other.settings or {}).get("bot_token")) == token:
                raise HTTPException(400, "Bu bot boshqa akkauntga ulangan")
    await store.update_user(u.id, {"bot_token": token})
    await manager_for(u.id).restart()
    return {"ok": True, "username": me.username}


class KeyIn(BaseModel):
    key: str


@router.post("/setup/ai")
async def setup_ai(body: KeyIn, u: User = Depends(require_user)):
    key = body.key.strip()
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": key})
    except Exception:
        raise HTTPException(400, "Google bilan bog'lanib bo'lmadi, birozdan keyin urining")
    if r.status_code != 200:
        raise HTTPException(400, "Gemini bu kalitni qabul qilmadi. Kalitni tekshiring")
    await store.update_user(u.id, {"gemini_api_key": key, "text_provider": "gemini"})
    return {"ok": True}


@router.post("/setup/admin-link")
async def admin_link(u: User = Depends(require_user)):
    """Botga /start bosilganda shu foydalanuvchining Telegram ID'si o'zi bog'lanadi."""
    m = manager_for(u.id)
    if not m.bot:
        raise HTTPException(400, "Avval botni ulang")
    code = secrets.token_urlsafe(12)
    for k in [k for k, v in link_codes.items() if v[0] == u.id or v[1] < time.time()]:
        link_codes.pop(k, None)
    link_codes[code] = (u.id, time.time() + 1800)
    return {"url": f"https://t.me/{m.username}?start={code}"}


# ---------------- Kanallar ----------------

@router.get("/catalog")
async def get_catalog():
    return catalog()


class NewChannel(BaseModel):
    channel: str
    groups: list[str] = []


def channel_ref(raw: str) -> str:
    raw = raw.strip()
    m = re.fullmatch(r"(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,64})/?", raw)
    if m:
        return "@" + m.group(1)
    if re.fullmatch(r"@?[A-Za-z][A-Za-z0-9_]{3,63}", raw):
        return "@" + raw.lstrip("@")
    if re.fullmatch(r"-100\d{5,15}", raw):
        return raw
    raise HTTPException(400, "Kanalni @username, t.me havolasi yoki -100… ID ko'rinishida yozing")


async def check_channel(u: User, ref: str):
    """Bot kanalda post yoza oladimi. (chat, xato matni)."""
    bot = manager_for(u.id).bot
    if not bot:
        return None, "Avval botni ulang"
    try:
        chat = await bot.get_chat(ref)
        member = await bot.get_chat_member(chat.id, bot.id)
    except Exception:
        return None, "Kanal topilmadi yoki bot unga qo'shilmagan"
    if chat.type != "channel":
        return None, "Bu kanal emas"
    if member.status != "administrator" or not getattr(member, "can_post_messages", False):
        return None, "Bot kanalda admin emas yoki «Xabar joylash» huquqi yo'q"
    return chat, None


@router.post("/channels")
async def add_channel(body: NewChannel, u: User = Depends(require_user)):
    ref = channel_ref(body.channel)
    chat, err = await check_channel(u, ref)
    if err:
        raise HTTPException(400, err)
    async with Session() as s:
        mine = (await s.scalars(select(Channel).where(Channel.user_id == u.id))).all()
        if any(str((c.settings or {}).get("channel_id")) in {ref, str(chat.id)} for c in mine):
            raise HTTPException(400, "Bu kanal allaqachon qo'shilgan")
        uname = f"@{chat.username}" if chat.username else str(chat.id)
        c = Channel(user_id=u.id, settings={
            "channel_name": chat.title[:120], "channel_id": uname,
            "channel_link": f"https://t.me/{chat.username}" if chat.username else "",
        })
        s.add(c)
        await s.commit()
    token = current_channel.set(c.id)
    try:
        await seed_sources([g for g in body.groups if isinstance(g, str)])
    finally:
        current_channel.reset(token)
    return channel_dict(c)


@router.get("/channels/{cid}/check")
async def channel_check(cid: int, u: User = Depends(require_user)):
    async with Session() as s:
        c = await s.get(Channel, cid)
    if not c or c.user_id != u.id:
        raise HTTPException(404)
    ref = (c.settings or {}).get("channel_id") or ""
    if not ref:
        return {"ok": False, "error": "Kanal ID kiritilmagan"}
    _, err = await check_channel(u, ref)
    return {"ok": not err, "error": err}
