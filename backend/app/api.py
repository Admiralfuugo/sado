"""Veb admin panel uchun REST API."""
import asyncio
import hashlib
import io
import re

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from PIL import Image
from pydantic import BaseModel
from sqlalchemy import func, select

from . import ai_writer, analytics, images, pipeline, store
from .config import SECRET_KEY
from .db import Channel, News, Post, Session, Source, User, current_channel, utcnow
from .scheduler import collect_cycle
from .telegram import current_manager, publish

router = APIRouter(prefix="/api")
signer = URLSafeTimedSerializer(SECRET_KEY, salt="admin")


def token_version(pw_hash: str) -> str:
    # Parol o'zgarsa, eski tokenlar avtomatik bekor bo'ladi
    return hashlib.sha256((pw_hash or "-").encode()).hexdigest()[:12]


def make_token(u: User) -> str:
    return signer.dumps({"u": u.id, "v": token_version(u.password_hash)})


async def require_user(authorization: str = Header(default="")) -> User:
    token = authorization.removeprefix("Bearer ").strip()
    try:
        data = signer.loads(token, max_age=7 * 86400)
    except BadSignature:
        raise HTTPException(401, "Kirish talab qilinadi")
    async with Session() as db:
        u = await db.get(User, data.get("u")) if isinstance(data, dict) and isinstance(data.get("u"), int) else None
    if not u or u.blocked or data.get("v") != token_version(u.password_hash):
        raise HTTPException(401, "Sessiya eskirgan, qayta kiring")
    return u


async def require_auth(u: User = Depends(require_user),
                       x_channel: str = Header(default="", alias="X-Channel")) -> User:
    """Foydalanuvchi va u tanlagan kanal. Keyingi barcha so'rovlar faqat shu kanal ma'lumotini ko'radi."""
    async with Session() as db:
        q = select(Channel.id).where(Channel.user_id == u.id).order_by(Channel.id)
        ids = list((await db.scalars(q)).all())
    cid = int(x_channel) if x_channel.isdigit() else (ids[0] if ids else None)
    if cid is None:
        raise HTTPException(409, "Avval kanal qo'shing")
    if cid not in ids:
        raise HTTPException(403, "Bu kanal sizga tegishli emas")
    current_channel.set(cid)
    return u


async def find_user(login: str) -> User | None:
    async with Session() as db:
        return await db.scalar(select(User).where(func.lower(User.login) == login.strip().lower()))


class LoginIn(BaseModel):
    username: str = "admin"
    password: str


@router.post("/login")
async def login(body: LoginIn):
    u = await find_user(body.username)
    if not u or u.blocked or not store.check_password(body.password, u.password_hash):
        await asyncio.sleep(1)
        raise HTTPException(401, "Login yoki parol noto'g'ri")
    return {"token": make_token(u)}


class AccountIn(BaseModel):
    current_password: str
    new_username: str | None = None
    new_password: str | None = None


@router.get("/account")
async def account(u: User = Depends(require_user)):
    return {"username": u.login, "name": u.name, "superadmin": u.is_superadmin}


@router.put("/account")
async def change_account(body: AccountIn, u: User = Depends(require_user)):
    if not store.check_password(body.current_password, u.password_hash):
        await asyncio.sleep(1)
        raise HTTPException(400, "Joriy parol noto'g'ri")
    async with Session() as db:
        u = await db.get(User, u.id)
        new_login = (body.new_username or "").strip()
        if new_login and new_login.lower() != u.login.lower():
            if not re.fullmatch(r"[A-Za-z0-9_.@+-]{3,120}", new_login):
                raise HTTPException(400, "Login 3-120 belgi: lotin harflari, raqam yoki email")
            other = await find_user(new_login)
            if other and other.id != u.id:
                raise HTTPException(400, "Bu login band")
            u.login = new_login
        if body.new_password:
            if len(body.new_password) < 8:
                raise HTTPException(400, "Yangi parol kamida 8 belgidan iborat bo'lsin")
            u.password_hash = store.hash_password(body.new_password)
        await db.commit()
    # Yangi token: shu brauzer chiqib ketmaydi, boshqa qurilmalardagi sessiyalar bekor bo'ladi
    return {"username": u.login, "token": make_token(u)}


auth = [Depends(require_auth)]


# ---------------- Kanallar ----------------

def channel_dict(c: Channel) -> dict:
    s = c.settings or {}
    return {"id": c.id, "name": s.get("channel_name") or f"Kanal {c.id}", "channel_id": s.get("channel_id", ""),
            "active": c.active}


@router.get("/channels")
async def list_channels(u: User = Depends(require_user)):
    async with Session() as db:
        rows = (await db.scalars(select(Channel).where(Channel.user_id == u.id).order_by(Channel.id))).all()
    return [channel_dict(c) for c in rows]


# ---------------- Holat ----------------

async def status_data() -> dict:
    s = await store.get_all()
    manager = await current_manager()
    day = pipeline.local_day_start_utc(s)
    async with Session() as db:
        async def count(*where):
            return await db.scalar(select(func.count(Post.id)).where(*where)) or 0

        data = {
            "today_published": await count(Post.status == "published", Post.published_at >= day),
            "pending": await count(Post.status == "pending"),
            "approved": await count(Post.status == "approved"),
            "failed_today": await count(Post.status == "failed", Post.created_at >= day),
            "news_today": await db.scalar(select(func.count(News.id)).where(News.created_at >= day)) or 0,
        }
    data.update(
        mode=s["mode"], paused=s["paused"], channel_name=s["channel_name"],
        bot_running=manager.running, bot_username=manager.username, bot_error=manager.error,
        last_collect=await store.get_state("last_collect"),
        configured={
            "bot": bool(s["bot_token"]), "channel": bool(s["channel_id"]),
            "admin": bool(s["admin_chat_id"]),
            "ai": bool(s["gemini_api_key"] if s["text_provider"] == "gemini" else s["anthropic_api_key"]),
            "image": (not s["images_enabled"]) or s["image_provider"] in {"card", "pollinations"}
                     or bool(s["cf_api_token"] and s["cf_account_id"] if s["image_provider"] == "cloudflare"
                             else s["openai_api_key"]),
            "logo": store.logo_path().exists(),
        },
    )
    return data


@router.get("/status", dependencies=auth)
async def status():
    return await status_data()


# ---------------- Sozlamalar ----------------

@router.get("/settings", dependencies=auth)
async def get_settings():
    return store.masked(await store.get_all())


@router.put("/settings", dependencies=auth)
async def put_settings(values: dict):
    changed = await store.update(values)
    if "bot_token" in changed:
        await (await current_manager()).restart()
    return {"changed": sorted(changed), "settings": store.masked(await store.get_all())}


# ---------------- Logo ----------------

@router.post("/logo", dependencies=auth)
async def upload_logo(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "Logo 5 MB dan kichik bo'lsin")
    try:
        img = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        raise HTTPException(400, "Rasm formati noto'g'ri (PNG tavsiya etiladi)")
    path = store.logo_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG")
    return {"ok": True}


@router.get("/logo", dependencies=auth)
async def get_logo():
    path = store.logo_path()
    if not path.exists():
        raise HTTPException(404, "Logo yuklanmagan")
    return Response(path.read_bytes(), media_type="image/png")


@router.get("/logo/preview", dependencies=auth)
async def logo_preview(scale: float = 0.15, margin: float = 0.03, opacity: float = 1.0):
    s = {"logo_enabled": True, "logo_scale": scale, "logo_margin": margin, "logo_opacity": opacity}
    data = await asyncio.to_thread(images.apply_logo, images.sample_raw(), s)
    return Response(data, media_type="image/jpeg")


# ---------------- Postlar ----------------

def post_dict(p: Post, original: str | None = None) -> dict:
    return {
        "id": p.id, "kind": p.kind, "title": p.title, "text": p.text, "image": p.image_file,
        "poll": p.poll, "status": p.status, "error": p.error, "message_id": p.message_id,
        "manual": p.kind == "news" and p.news_id is None,
        "original": original,  # Isend: botga tashlangan asl matn
        "has_photo": bool(p.news_id) and pipeline.original_photo(p.news_id).exists(),
        "created_at": p.created_at.isoformat() + "Z",
        "published_at": p.published_at.isoformat() + "Z" if p.published_at else None,
    }


@router.get("/posts", dependencies=auth)
async def list_posts(status: str | None = None, limit: int = 50, isend: bool = False):
    q = select(Post, News).join(News, News.id == Post.news_id, isouter=True).order_by(Post.id.desc()).limit(min(limit, 200))
    if status:
        q = q.where(Post.status == status)
    if isend:
        q = q.where(Post.news_id.in_(pipeline.isend_ids()))
    async with Session() as db:
        return [post_dict(p, n.summary if pipeline.is_isend(n) else None) for p, n in (await db.execute(q)).all()]


@router.post("/posts", dependencies=auth)
async def create_post(
    title: str = Form(""), body: str = Form(""), image_mode: str = Form("none"),
    image_prompt: str = Form(""), with_logo: bool = Form(True), with_signature: bool = Form(True),
    queue: bool = Form(False), file: UploadFile | None = File(None),
):
    """Qo'lda post yaratadi. Kanalga chiqarmaydi: navbatga (queue) yoki qoralamaga qo'yadi."""
    if not title.strip() and not body.strip():
        raise HTTPException(400, "Sarlavha yoki matn yozing")
    if image_mode not in {"none", "upload", "ai", "card"}:
        raise HTTPException(400, "Rasm turi noto'g'ri")
    s = await store.get_all()
    limit = 4096 if image_mode == "none" else 1024
    n = pipeline.visible_length(pipeline.manual_text(title, body, with_signature, s))
    if n > limit:
        raise HTTPException(400, f"Matn juda uzun: {n} belgi, {'rasmsiz' if limit == 4096 else 'rasmli'} post uchun limit {limit}")
    image = None
    if image_mode == "upload":
        data = await file.read() if file else b""
        if not data:
            raise HTTPException(400, "Rasm tanlanmagan")
        if len(data) > 15 * 1024 * 1024:
            raise HTTPException(400, "Rasm 15 MB dan kichik bo'lsin")
        try:
            image = await images.save_upload(data, with_logo)
        except Exception:
            raise HTTPException(400, "Rasm formati noto'g'ri (JPG, PNG yoki WEBP yuklang)")
    elif image_mode == "card":
        head = title.strip() or re.sub(r"\*\*|\[|\]\([^)]*\)", "", body.strip().splitlines()[0])
        prompt = ""
        if s["card_background"] == "ai":
            try:
                prompt = await ai_writer.image_prompt_for(image_prompt.strip() or f"{title}\n{body}")
            except Exception:
                pass  # fon tavsifi chiqmasa, oddiy ko'k fon ishlatiladi
        data, _ = await images.build_card(prompt, head, s)
        image = await images.save_upload(data, with_logo and bool(images.card_title(head)))
    elif image_mode == "ai":
        try:
            prompt = await ai_writer.image_prompt_for(image_prompt.strip() or f"{title}\n{body}")
            data = await images.generate(prompt, s)
        except Exception as exc:
            raise HTTPException(400, f"AI rasm yaratilmadi: {exc}")
        if not data:
            raise HTTPException(400, "AI rasm xizmati hozir band. Birozdan keyin urining yoki rasm yuklang")
        image = await images.save_upload(data, with_logo)
    return await _one(await pipeline.create_manual_post(title, body, with_signature, image, queue))


class PostPatch(BaseModel):
    text: str | None = None
    status: str | None = None


@router.patch("/posts/{pid}", dependencies=auth)
async def patch_post(pid: int, body: PostPatch):
    async with Session() as db:
        p = await db.get(Post, pid)
        if not p:
            raise HTTPException(404)
        if body.text is not None:
            p.text = body.text
        if body.status in {"pending", "approved", "rejected"}:
            p.status = body.status
        await db.commit()
        return post_dict(p)


@router.delete("/posts/{pid}", dependencies=auth)
async def delete_post(pid: int):
    async with Session() as db:
        p = await db.get(Post, pid)
        if p:
            await db.delete(p)
            await db.commit()
    return {"ok": True}


async def _one(pid: int) -> dict:
    async with Session() as db:
        p = await db.get(Post, pid)
        if not p:
            raise HTTPException(404)
        return post_dict(p)


@router.post("/posts/{pid}/publish", dependencies=auth)
async def publish_post(pid: int):
    if not await publish(pid):
        p = await _one(pid)
        raise HTTPException(400, p.get("error") or "Chiqarib bo'lmadi")
    return await _one(pid)


@router.post("/posts/{pid}/regenerate-text", dependencies=auth)
async def regen_text(pid: int):
    try:
        await pipeline.regenerate_text(pid)
    except Exception as exc:
        raise HTTPException(400, str(exc))
    return await _one(pid)


@router.post("/posts/{pid}/regenerate-image", dependencies=auth)
async def regen_image(pid: int):
    try:
        await pipeline.regenerate_image(pid)
    except Exception as exc:
        raise HTTPException(400, str(exc))
    return await _one(pid)


@router.post("/posts/{pid}/original-image", dependencies=auth)
async def original_image(pid: int):
    try:
        await pipeline.use_original_photo(pid)
    except Exception as exc:
        raise HTTPException(400, str(exc))
    return await _one(pid)


# ---------------- Manbalar ----------------

class SourceIn(BaseModel):
    name: str
    url: str
    enabled: bool = True


def source_dict(x: Source) -> dict:
    return {"id": x.id, "name": x.name, "url": x.url, "enabled": x.enabled, "last_error": x.last_error}


@router.get("/sources", dependencies=auth)
async def list_sources():
    async with Session() as db:
        return [source_dict(x) for x in (await db.scalars(select(Source).order_by(Source.id))).all()]


@router.post("/sources", dependencies=auth)
async def add_source(body: SourceIn):
    async with Session() as db:
        if await db.scalar(select(Source.id).where(Source.url == body.url)):
            raise HTTPException(400, "Bu manba allaqachon bor")
        x = Source(name=body.name, url=body.url, enabled=body.enabled)
        db.add(x)
        await db.commit()
        return source_dict(x)


@router.put("/sources/{sid}", dependencies=auth)
async def edit_source(sid: int, body: SourceIn):
    async with Session() as db:
        x = await db.get(Source, sid)
        if not x:
            raise HTTPException(404)
        x.name, x.url, x.enabled = body.name, body.url, body.enabled
        await db.commit()
        return source_dict(x)


@router.delete("/sources/{sid}", dependencies=auth)
async def delete_source(sid: int):
    async with Session() as db:
        x = await db.get(Source, sid)
        if x:
            await db.delete(x)
            await db.commit()
    return {"ok": True}


# ---------------- Amallar ----------------

@router.post("/actions/collect", dependencies=auth)
async def act_collect():
    asyncio.create_task(collect_cycle())  # vazifa joriy kanal kontekstini o'zi bilan oladi
    return {"ok": True, "message": "Yig'ish boshlandi, 1-3 daqiqada postlar paydo bo'ladi"}


@router.post("/actions/poll", dependencies=auth)
async def act_poll():
    try:
        pid = await pipeline.create_poll()
    except Exception as exc:
        raise HTTPException(400, str(exc))
    return {"ok": bool(pid), "id": pid}


@router.post("/actions/digest", dependencies=auth)
async def act_digest():
    pid = await pipeline.create_digest()
    if not pid:
        raise HTTPException(400, "Bugun chiqqan yangiliklar 3 tadan kam")
    return {"ok": True, "id": pid}


@router.post("/actions/test-bot", dependencies=auth)
async def act_test_bot():
    s = await store.get_all()
    manager = await current_manager()
    bot = manager.bot
    if not bot:
        raise HTTPException(400, manager.error or "Bot ishlamayapti")
    result = {"bot": f"@{manager.username}"}
    if s["admin_chat_id"]:
        try:
            await bot.send_message(s["admin_chat_id"], "✅ Bot panel bilan bog'langan")
            result["admin"] = "Xabar yuborildi"
        except Exception as exc:
            result["admin"] = f"Xato: {exc} (botga /start yozganmisiz?)"
    if s["channel_id"]:
        try:
            m = await bot.get_chat_member(s["channel_id"], bot.id)
            ok = m.status in ("administrator", "creator") and getattr(m, "can_post_messages", True)
            result["channel"] = "Bot kanal admini ✅" if ok else "Bot kanalda admin emas ❌"
        except Exception as exc:
            result["channel"] = f"Xato: {exc}"
    return result


# ---------------- Statistika ----------------

@router.get("/stats", dependencies=auth)
async def stats(range: str = "7d"):
    if range not in analytics.RANGES:
        raise HTTPException(400, "Noto'g'ri davr")
    return await analytics.build(range)
