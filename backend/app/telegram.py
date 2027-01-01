"""Telegram botlar: har foydalanuvchining o'z boti — tasdiqlash tugmalari, Isend va kanalga chiqarish."""
import asyncio
import hashlib
import hmac
import html
import logging
import time

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    Update,
)
from sqlalchemy import select

from . import store
from .config import MEDIA_DIR, PUBLIC_URL, SECRET_KEY
from .db import Channel, Post, Session, Stat, User, current_channel, utcnow

log = logging.getLogger(__name__)


ISEND_BTN, STATUS_BTN = "📥 Isend", "📊 Holat"
MENU = ReplyKeyboardMarkup(resize_keyboard=True, is_persistent=True, keyboard=[
    [KeyboardButton(text=ISEND_BTN), KeyboardButton(text=STATUS_BTN)]])
ISEND_HELP = (
    "📥 <b>Isend</b>\n\nMenga tayyorlanadigan postni yuboring yoki boshqa kanaldan forward qiling: "
    "matn, izohli rasm yoki maqola havolasi.\n\nUni kanalingiz uslubida qayta yozib, rasmi va tugmalari bilan "
    "shu yerga qaytaraman. Siz tasdiqlamaguningizcha kanalga chiqmaydi."
)


# Server ochiq HTTPS manzilda bo'lsa, botlar webhook bilan ishlaydi: Telegram yangilanishni
# /tg/{foydalanuvchi} ga yuboradi. Kompyuterda (manzil yo'q) har bot polling bilan ishlaydi.
WEBHOOK = PUBLIC_URL.startswith("https://")


def webhook_secret(user_id: int) -> str:
    return hmac.new(SECRET_KEY.encode(), f"tg:{user_id}".encode(), hashlib.sha256).hexdigest()[:48]


class BotManager:
    """Bitta foydalanuvchining boti."""

    def __init__(self, user_id: int):
        self.user_id = user_id
        self.bot: Bot | None = None
        self.dp: Dispatcher | None = None
        self.task: asyncio.Task | None = None
        self.username: str | None = None
        self.error: str | None = None

    @property
    def running(self) -> bool:
        if WEBHOOK:
            return self.bot is not None and self.error is None
        return self.task is not None and not self.task.done()

    async def feed(self, data: dict) -> None:
        """Webhook orqali kelgan yangilanish."""
        if not self.bot or not self.dp:
            return
        try:
            await self.dp.feed_update(self.bot, Update.model_validate(data, context={"bot": self.bot}))
        except Exception:
            log.exception("Yangilanishni qayta ishlashda xato (foydalanuvchi %s)", self.user_id)

    async def start(self) -> None:
        token = (await store.user_settings(self.user_id))["bot_token"]
        if not token:
            self.error = "Bot tokeni kiritilmagan"
            return
        try:
            bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
            me = await bot.get_me()
        except Exception as exc:
            self.error = f"Bot ishga tushmadi: {exc}"
            log.error("Foydalanuvchi %s: %s", self.user_id, self.error)
            return
        self.bot, self.username, self.error = bot, me.username, None
        try:  # "/" menyusida ko'rinadigan buyruqlar
            await bot.set_my_commands([
                BotCommand(command="isend", description="Post tashlab, kanalga tayyorlatish"),
                BotCommand(command="status", description="Bugungi holat"),
                BotCommand(command="pause", description="Avtomatik ishni to'xtatish"),
                BotCommand(command="resume", description="Avtomatik ishni davom ettirish"),
            ])
        except Exception as exc:
            log.warning("Bot menyusi o'rnatilmadi: %s", exc)
        self.dp = Dispatcher()
        self.dp.include_router(make_router(self.user_id))
        if WEBHOOK:
            try:
                await bot.set_webhook(f"{PUBLIC_URL}/tg/{self.user_id}", secret_token=webhook_secret(self.user_id),
                                      allowed_updates=["message", "callback_query"])
            except Exception as exc:
                self.error = f"Webhook o'rnatilmadi: {exc}"
                log.error("Foydalanuvchi %s: %s", self.user_id, self.error)
        else:
            try:
                await bot.delete_webhook()  # avval serverda ishlagan bo'lsa
            except Exception:
                pass
            self.task = asyncio.create_task(
                self.dp.start_polling(bot, handle_signals=False,
                                      allowed_updates=["message", "callback_query"])
            )
        log.info("Bot ishga tushdi: @%s (foydalanuvchi %s, %s)", me.username, self.user_id,
                 "webhook" if WEBHOOK else "polling")

    async def stop(self) -> None:
        if self.dp:
            try:
                await self.dp.stop_polling()
            except Exception:
                pass
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except BaseException:
                pass
        if self.bot:
            await self.bot.session.close()
        self.bot = self.dp = self.task = None

    async def restart(self) -> None:
        await self.stop()
        await self.start()


managers: dict[int, BotManager] = {}
link_codes: dict[str, tuple[int, float]] = {}  # /start kodi -> (foydalanuvchi, muddati): admin ID'ni bog'lash


def manager_for(user_id: int) -> BotManager:
    if user_id not in managers:
        managers[user_id] = BotManager(user_id)
    return managers[user_id]


async def channel_owner(cid: int | None = None) -> int:
    async with Session() as s:
        return (await s.get(Channel, cid or store.need_channel())).user_id


async def current_manager() -> BotManager:
    return manager_for(await channel_owner())


async def start_all() -> None:
    async with Session() as s:
        ids = (await s.scalars(select(User.id).where(User.blocked.is_(False)))).all()
    for uid in ids:
        await manager_for(uid).start()


async def stop_all() -> None:
    for m in list(managers.values()):
        await m.stop()


async def is_admin(user_id: int, tg_id: int) -> bool:
    admin = str((await store.user_settings(user_id))["admin_chat_id"] or "").strip()
    return bool(admin) and admin == str(tg_id)


async def user_channels(user_id: int) -> list[int]:
    async with Session() as s:
        return list((await s.scalars(
            select(Channel.id).where(Channel.user_id == user_id, Channel.active.is_(True)).order_by(Channel.id)
        )).all())


def post_keyboard(post: Post) -> InlineKeyboardMarkup:
    p = post.id
    rows = [[
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"p:ok:{p}"),
        InlineKeyboardButton(text="🚀 Hozir chiqarish", callback_data=f"p:now:{p}"),
    ]]
    if post.kind == "news" and post.news_id:
        from .pipeline import original_photo

        if original_photo(post.news_id).exists():
            rows.append([InlineKeyboardButton(text="📷 Asl rasmni qo'yish", callback_data=f"p:org:{p}")])
        rows.append([
            InlineKeyboardButton(text="🔄 Matnni qayta yozish", callback_data=f"p:txt:{p}"),
            InlineKeyboardButton(text="🖼 Yangi rasm", callback_data=f"p:img:{p}"),
        ])
    rows.append([InlineKeyboardButton(text="❌ Rad etish", callback_data=f"p:no:{p}")])
    if PUBLIC_URL.startswith("https://"):
        rows.append([InlineKeyboardButton(text="✏️ Panelda tahrirlash", url=f"{PUBLIC_URL}/posts/")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def poll_preview(post: Post) -> str:
    d = post.poll or {}
    lines = [f"📊 <b>{'Viktorina' if d.get('type') == 'quiz' else 'So‘rovnoma'}</b>",
             html.escape(d.get("question", ""))]
    for i, o in enumerate(d.get("options", [])):
        mark = " ✅" if d.get("type") == "quiz" and i == d.get("correct_index") else ""
        lines.append(f"• {html.escape(o)}{mark}")
    return "\n".join(lines)


async def send_preview(post_id: int) -> None:
    """Joriy kanal postini kanal egasiga tasdiqlash uchun yuboradi."""
    bot = (await current_manager()).bot
    admin = await store.get("admin_chat_id")
    if not bot or not admin:
        return
    async with Session() as db:
        post = await db.get(Post, post_id)
    if not post:
        return
    kb = post_keyboard(post)
    try:
        if post.kind == "poll":
            await bot.send_message(admin, poll_preview(post), reply_markup=kb)
        elif post.image_file and (MEDIA_DIR / post.image_file).exists():
            await bot.send_photo(admin, FSInputFile(MEDIA_DIR / post.image_file),
                                 caption=post.text, reply_markup=kb)
        else:
            await bot.send_message(admin, post.text, reply_markup=kb)
    except Exception as exc:
        log.warning("Preview yuborilmadi: %s", exc)


async def record_subscribers() -> None:
    """Joriy kanal obunachilar sonini hozirgi vaqt bilan saqlaydi."""
    ch = await store.get("channel_id")
    bot = (await current_manager()).bot
    if not bot or not ch:
        return
    try:
        count = await bot.get_chat_member_count(ch)
        async with Session() as db:
            db.add(Stat(subscribers=count))
            await db.commit()
    except Exception as exc:
        log.warning("Statistika olinmadi (kanal %s): %s", store.need_channel(), exc)


async def publish(post_id: int) -> bool:
    """Joriy kanal postini kanalga chiqaradi. Muvaffaqiyatli bo'lsa True."""
    bot = (await current_manager()).bot
    s = await store.get_all()
    await record_subscribers()  # post ta'sirini solishtirish uchun boshlang'ich qiymat
    async with Session() as db:
        post = await db.get(Post, post_id)
        if not post or post.status == "published":
            return False
        try:
            if not bot:
                raise RuntimeError("Bot ishlamayapti")
            if not s["channel_id"]:
                raise RuntimeError("Kanal ID kiritilmagan")
            ch = s["channel_id"]
            if post.kind == "poll":
                d = post.poll or {}
                quiz = d.get("type") == "quiz"
                msg = await bot.send_poll(
                    ch, d["question"], d["options"], is_anonymous=True,
                    type="quiz" if quiz else "regular",
                    correct_option_id=int(d.get("correct_index", 0)) if quiz else None,
                    explanation=(d.get("explanation") or None) if quiz else None,
                )
            elif post.image_file and (MEDIA_DIR / post.image_file).exists():
                msg = await bot.send_photo(ch, FSInputFile(MEDIA_DIR / post.image_file),
                                           caption=post.text)
            else:
                msg = await bot.send_message(ch, post.text)
            post.status, post.message_id = "published", msg.message_id
            post.published_at, post.error = utcnow(), None
            await db.commit()
            return True
        except Exception as exc:
            log.exception("Chiqarishda xato (post %s)", post_id)
            post.status, post.error = "failed", str(exc)[:1000]
            await db.commit()
            return False


def make_router(user_id: int) -> Router:
    r = Router()
    waiting: dict[str, tuple[str, str | None, float]] = {}  # Isend: kanal tanlanishini kutayotgan xabarlar

    async def admin(m) -> bool:
        return await is_admin(user_id, m.from_user.id)

    async def names(ids: list[int]) -> dict[int, str]:
        async with Session() as s:
            rows = (await s.scalars(select(Channel).where(Channel.id.in_(ids)))).all()
        return {c.id: (c.settings or {}).get("channel_name") or f"Kanal {c.id}" for c in rows}

    async def set_paused(m: Message, value: bool) -> None:
        ids = await user_channels(user_id)
        for cid in ids:
            token = current_channel.set(cid)
            try:
                await store.update({"paused": value})
            finally:
                current_channel.reset(token)
        if not ids:
            await m.answer("⚠️ Avval panelda kanal qo'shing.")
        elif value:
            await m.answer(f"⏸ Avtomatik ish to'xtatildi ({len(ids)} ta kanal). Davom ettirish: /resume")
        else:
            await m.answer(f"▶️ Avtomatik ish davom etmoqda ({len(ids)} ta kanal)")

    async def make_isend(m: Message, cid: int, text: str, photo_id: str | None, key: str) -> None:
        from . import pipeline

        current_channel.set(cid)
        wait = await m.answer("⏳ Post tayyorlanmoqda, odatda 1-3 daqiqa…")
        try:
            photo = (await m.bot.download(photo_id)).read() if photo_id else None
            await pipeline.create_isend(key, text, photo)
            await wait.delete()
        except Exception as exc:
            log.warning("Isend xatosi: %s", exc)
            await wait.edit_text(f"⚠️ Tayyorlab bo'lmadi: {html.escape(str(exc)[:300])}")

    @r.message(CommandStart())
    async def on_start(m: Message):
        arg = (m.text or "").split(maxsplit=1)[1:]
        link = link_codes.get(arg[0]) if arg else None
        if link and link[0] == user_id and link[1] > time.time():
            link_codes.pop(arg[0], None)
            await store.update_user(user_id, {"admin_chat_id": str(m.from_user.id)})
            await m.answer("✅ Bot panelingizga ulandi. Endi postlar tasdiqlash uchun shu yerga keladi.\n\n"
                           "📥 Isend: menga istalgan postni yuboring, kanal uslubida tayyorlab beraman.", reply_markup=MENU)
            return
        txt = f"Salom! Sizning Telegram ID: <code>{m.from_user.id}</code>\n\n"
        ok = await admin(m)
        if ok:
            txt += "Siz adminsiz ✅\nBuyruqlar: /pause, /resume, /status\n\n📥 Isend: menga istalgan postni yuboring yoki forward qiling, kanal uslubida tayyorlab beraman."
        else:
            txt += "Botni ulash uchun panelda «Telegram'ni ulash» tugmasini bosing."
        await m.answer(txt, reply_markup=MENU if ok else None)

    @r.message(Command("pause"))
    async def on_pause(m: Message):
        if await admin(m):
            await set_paused(m, True)

    @r.message(Command("resume"))
    async def on_resume(m: Message):
        if await admin(m):
            await set_paused(m, False)

    @r.message(Command("isend"))
    @r.message(F.text.strip().lower().in_({ISEND_BTN.lower(), "isend"}))
    async def on_isend_help(m: Message):
        if await admin(m):
            await m.answer(ISEND_HELP, reply_markup=MENU)

    @r.message(Command("status"))
    @r.message(F.text == STATUS_BTN)
    async def on_status(m: Message):
        if not await admin(m):
            return
        from .api import status_data

        ids = await user_channels(user_id)
        if not ids:
            await m.answer("⚠️ Avval panelda kanal qo'shing.")
            return
        title, parts = await names(ids), []
        for cid in ids:
            token = current_channel.set(cid)
            try:
                st = await status_data()
            finally:
                current_channel.reset(token)
            parts.append(
                f"<b>{html.escape(title[cid])}</b>\n"
                f"Rejim: {st['mode']}{' (pauza)' if st['paused'] else ''}\n"
                f"Bugun chiqdi: {st['today_published']}\n"
                f"Tasdiq kutmoqda: {st['pending']}\nNavbatda: {st['approved']}"
            )
        await m.answer("\n\n".join(parts))

    @r.message(F.chat.type == "private")
    async def on_isend(m: Message):
        if not await admin(m):
            return
        text = m.text or m.caption or ""
        if text.startswith("/") or (m.media_group_id and not text):
            return  # noma'lum buyruq yoki albomning matnsiz rasmlari
        if not text:
            log.info("Isend: matnsiz xabar (%s)", m.content_type)
            await m.reply("⚠️ Bu xabarda matn yo'q, shuning uchun post tayyorlay olmadim. Matnli post yoki izohli rasm yuboring.")
            return
        ids = await user_channels(user_id)
        if not ids:
            await m.reply("⚠️ Avval panelda kanal qo'shing.")
            return
        log.info("Isend: post qabul qilindi (%d belgi)", len(text))
        photo_id = m.photo[-1].file_id if m.photo else None
        key = f"{m.chat.id}:{m.message_id}"
        if len(ids) == 1:
            await make_isend(m, ids[0], text, photo_id, key)
            return
        waiting[key] = (text, photo_id, time.monotonic())  # kanal tanlanguncha xotirada turadi
        for k in [k for k, v in waiting.items() if time.monotonic() - v[2] > 3600]:
            waiting.pop(k, None)
        title = await names(ids)
        await m.reply("📥 Qaysi kanal uchun tayyorlay?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=title[c], callback_data=f"i:{c}:{m.message_id}")] for c in ids
        ]))

    @r.callback_query(F.data.startswith("i:"))
    async def on_isend_channel(c: CallbackQuery):
        if not await admin(c):
            await c.answer("Ruxsat yo'q", show_alert=True)
            return
        _, cid, mid = c.data.split(":")
        key = f"{c.message.chat.id}:{mid}"
        if int(cid) not in await user_channels(user_id):
            await c.answer("Kanal topilmadi", show_alert=True)
            return
        item = waiting.pop(key, None)
        if not item:
            await c.answer("Xabar eskirgan, postni qayta yuboring", show_alert=True)
            return
        await c.answer("⏳")
        try:
            await c.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await make_isend(c.message, int(cid), item[0], item[1], key)

    @r.callback_query(F.data.startswith("p:"))
    async def on_post_action(c: CallbackQuery):
        if not await admin(c):
            await c.answer("Ruxsat yo'q", show_alert=True)
            return
        from . import pipeline

        _, act, pid = c.data.split(":")
        pid = int(pid)
        async with Session() as db:  # post shu foydalanuvchi kanaliga tegishlimi
            post = await db.get(Post, pid)
        if not post or post.channel_id not in await user_channels(user_id):
            await c.answer("Post topilmadi", show_alert=True)
            return
        current_channel.set(post.channel_id)
        await c.answer("⏳")
        try:
            await c.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        if act == "ok":
            await pipeline.set_status(pid, "approved")
            await c.message.reply("✅ Navbatga qo'yildi")
        elif act == "no":
            await pipeline.set_status(pid, "rejected")
            await c.message.reply("❌ Rad etildi")
        elif act == "now":
            ok = await publish(pid)
            await c.message.reply("🚀 Kanalga chiqdi" if ok else "⚠️ Chiqarib bo'lmadi, panelda xatoni ko'ring")
        elif act in ("txt", "img", "org"):
            try:
                if act == "txt":
                    await pipeline.regenerate_text(pid)
                elif act == "org":
                    await pipeline.use_original_photo(pid)
                else:
                    await pipeline.regenerate_image(pid)
                await send_preview(pid)
            except Exception as exc:
                await c.message.reply(f"⚠️ Xato: {html.escape(str(exc))}")

    return r
