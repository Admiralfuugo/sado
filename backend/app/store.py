"""Sozlamalar: foydalanuvchiniki (bot, AI kalitlari) va kanalniki (nom, jadval, logo).

Hamma funksiyalar `db.current_channel` da turgan kanal (va uning egasi) uchun ishlaydi.
"""
import base64
import hashlib
import hmac
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select

from .config import DATA_DIR, SECRET_KEY
from .db import Channel, Session, Setting, User, current_channel

USER_DEFAULTS: dict = {
    # Telegram bot
    "bot_token": "",
    "admin_chat_id": "",
    # AI — matn
    "text_provider": "gemini",  # gemini | claude
    "gemini_api_key": "",
    "gemini_model": "gemini-3.5-flash-lite",
    "anthropic_api_key": "",
    "anthropic_model": "claude-sonnet-5-5",
    # AI — rasm
    "image_provider": "card",  # card | cloudflare | pollinations | openai
    "cf_account_id": "",
    "cf_api_token": "",
    "cf_image_model": "@cf/black-forest-labs/flux-1-schnell",
    "openai_api_key": "",
    "image_model": "gpt-image-1",
}
CHANNEL_DEFAULTS: dict = {
    "channel_name": "SADO 365",
    "channel_id": "",  # @kanal yoki -100...
    "channel_link": "",  # https://t.me/kanal
    "instagram_link": "",  # bo'lsa, post ostida Telegram | Instagram
    "card_background": "ai",  # ai | plain
    "images_enabled": True,
    # Ish rejimi
    "mode": "approval",  # approval | auto
    "paused": False,
    "timezone": "Asia/Tashkent",
    "posts_per_day": 8,
    "min_interval_min": 90,
    "active_from": "08:00",
    "active_to": "23:00",
    "min_score": 7,
    "digest_enabled": True,
    "digest_time": "21:00",
    "polls_enabled": True,
    "poll_times": ["13:00", "18:00"],
    # Logo
    "logo_enabled": True,
    "logo_scale": 0.15,
    "logo_margin": 0.03,
    "logo_opacity": 1.0,
}
USER_KEYS, CHANNEL_KEYS = set(USER_DEFAULTS), set(CHANNEL_DEFAULTS)
DEFAULTS = {**USER_DEFAULTS, **CHANNEL_DEFAULTS}
SECRET_KEYS = {"bot_token", "anthropic_api_key", "openai_api_key", "gemini_api_key", "cf_api_token"}

# ---------------- Shifrlash va parollar ----------------

_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(("sado:" + SECRET_KEY).encode()).digest()))


def encrypt(value: str) -> str:
    return "enc:" + _fernet.encrypt(value.encode()).decode() if value else ""


def decrypt(value) -> str:
    if isinstance(value, str) and value.startswith("enc:"):
        try:
            return _fernet.decrypt(value[4:].encode()).decode()
        except InvalidToken:
            return ""  # SECRET_KEY o'zgargan: kalitni qayta kiritish kerak
    return value or ""


def encrypt_all(values: dict) -> dict:
    return {k: encrypt(str(v)) if k in SECRET_KEYS and v else v for k, v in values.items()}


def hash_password(pw: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000)
    return f"{salt}${dk.hex()}"


def check_password(pw: str, stored: str) -> bool:
    if not stored or "$" not in stored:
        return False
    return hmac.compare_digest(hash_password(pw, stored.split("$", 1)[0]), stored)


# ---------------- Sozlamalar ----------------

def clean(key: str, value):
    """Telegram ID'lar "9 220 059 264" kabi (oddiy yoki maxsus) bo'sh joylar bilan nusxalanishi mumkin."""
    return "".join(str(value or "").split()) if key in ("admin_chat_id", "channel_id") else value


def need_channel() -> int:
    cid = current_channel.get()
    if cid is None:
        raise RuntimeError("Kanal tanlanmagan")
    return cid


def merge(user: User | None, channel: Channel | None) -> dict:
    data = dict(DEFAULTS)
    for src, keys in ((user.settings if user else {}, USER_KEYS), (channel.settings if channel else {}, CHANNEL_KEYS)):
        for k, v in (src or {}).items():
            if k in keys:
                data[k] = clean(k, decrypt(v) if k in SECRET_KEYS else v)
    return data


async def load(cid: int | None = None) -> tuple[User, Channel]:
    async with Session() as s:
        ch = await s.get(Channel, cid or need_channel())
        if not ch:
            raise RuntimeError("Kanal topilmadi")
        return await s.get(User, ch.user_id), ch


async def get_all(cid: int | None = None) -> dict:
    return merge(*await load(cid))


async def user_settings(user_id: int) -> dict:
    async with Session() as s:
        return merge(await s.get(User, user_id), None)


async def get(key: str):
    return (await get_all())[key]


async def update(values: dict) -> set[str]:
    """Faqat ma'lum kalitlarni saqlaydi. Yashirin (maskalangan) qiymatlar o'tkazib yuboriladi."""
    changed: set[str] = set()
    async with Session() as s:
        ch = await s.get(Channel, need_channel())
        user = await s.get(User, ch.user_id)
        u, c = dict(user.settings or {}), dict(ch.settings or {})
        for k, v in values.items():
            if k not in DEFAULTS:
                continue
            if k in SECRET_KEYS and (v is None or "•" in str(v)):
                continue
            v = clean(k, v)
            target = u if k in USER_KEYS else c
            old = decrypt(target.get(k, DEFAULTS[k])) if k in SECRET_KEYS else target.get(k, DEFAULTS[k])
            if old != v:
                target[k] = encrypt(v) if k in SECRET_KEYS else v
                changed.add(k)
        user.settings, ch.settings = u, c
        await s.commit()
    return changed


async def update_user(user_id: int, values: dict) -> None:
    """Kanalsiz holatda foydalanuvchi sozlamasini yozadi (sozlash ustasi uchun)."""
    async with Session() as s:
        user = await s.get(User, user_id)
        u = dict(user.settings or {})
        for k, v in values.items():
            if k in USER_KEYS:
                v = clean(k, v)
                u[k] = encrypt(v) if k in SECRET_KEYS else v
        user.settings = u
        await s.commit()


def masked(data: dict) -> dict:
    out = dict(data)
    for k in SECRET_KEYS:
        v = out.get(k) or ""
        out[k] = (v[:4] + "••••" + v[-4:]) if len(v) > 10 else ("••••" if v else "")
    return out


def logo_path(cid: int | None = None) -> Path:
    return DATA_DIR / "logos" / f"{cid or need_channel()}.png"


# ---------------- Ichki holat (oxirgi dayjest sanasi va h.k.) ----------------

def _state_key(key: str) -> str:
    return f"_c{need_channel()}:{key}"


async def get_state(key: str, default=None):
    async with Session() as s:
        row = await s.get(Setting, _state_key(key))
    return default if row is None else row.value


async def set_state(key: str, value) -> None:
    async with Session() as s:
        row = await s.get(Setting, _state_key(key))
        if row is None:
            s.add(Setting(key=_state_key(key), value=value))
        else:
            row.value = value
        await s.commit()


async def active_channels() -> list[int]:
    async with Session() as s:
        return list((await s.scalars(
            select(Channel.id).join(User, User.id == Channel.user_id)
            .where(Channel.active.is_(True), User.blocked.is_(False)).order_by(Channel.id)
        )).all())
