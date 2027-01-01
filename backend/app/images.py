"""AI rasm yaratish va logoni pastki o'ng burchakka joylash."""
import asyncio
import base64
import io
import logging
import re
import time
import uuid
from pathlib import Path

import httpx
import trafilatura
from openai import AsyncOpenAI
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

from . import store
from .config import MEDIA_DIR

log = logging.getLogger(__name__)
SIZE = (1280, 720)


STYLE = " Photorealistic news photography, 16:9, no text, no watermark."
# Kartochka foni: haqiqiy voqea fotosurati deb o'ylanmasligi uchun illyustratsiya uslubida
CARD_STYLE = (" Vibrant editorial illustration, bright daylight, vivid saturated colors, high contrast, sharp focus, "
              "one large instantly recognizable main subject in the upper center, no text, no letters, no watermark.")


async def generate(prompt: str, s: dict, style: str = STYLE) -> bytes | None:
    """Tanlangan provayder; ishlamasa — bepul Pollinations zaxira sifatida."""
    if not prompt:
        return None
    prompt = prompt.strip() + style
    provider = s["image_provider"]
    if provider == "card":  # kartochka foni: kalit bo'lsa Cloudflare, bo'lmasa Pollinations
        provider = "cloudflare" if s["cf_account_id"] and s["cf_api_token"] else "pollinations"
    try:
        if provider == "cloudflare":
            data = await gen_cloudflare(prompt, s)
        elif provider == "openai":
            data = await gen_openai(prompt, s)
        else:
            data = await gen_pollinations(prompt)
        if data:
            return data
    except Exception as exc:
        log.warning("%s rasm xatosi: %s", provider, exc)
    if provider != "pollinations":
        try:
            return await gen_pollinations(prompt)
        except Exception as exc:
            log.warning("Pollinations rasm xatosi: %s", exc)
    return None


async def gen_cloudflare(prompt: str, s: dict) -> bytes | None:
    if not s["cf_account_id"] or not s["cf_api_token"]:
        raise RuntimeError("Cloudflare Account ID yoki API token sozlanmagan")
    url = (f"https://api.cloudflare.com/client/v4/accounts/{s['cf_account_id'].strip()}"
           f"/ai/run/{s['cf_image_model']}")
    async with httpx.AsyncClient(timeout=120) as c:
        r = await c.post(url, json={"prompt": prompt, "steps": 6},
                         headers={"Authorization": f"Bearer {s['cf_api_token'].strip()}"})
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text[:300]}")
    if r.headers.get("content-type", "").startswith("image/"):
        return r.content
    img = (r.json().get("result") or {}).get("image")
    return base64.b64decode(img) if img else None


# Pollinations bepul limiti: bitta IP uchun 45 soniyada 1 ta rasm
POLL_GAP = 50
_poll_lock = asyncio.Lock()
_poll_last = 0.0


async def gen_pollinations(prompt: str, attempts: int = 3) -> bytes | None:
    """So'rovlarni navbat bilan, limitga rioya qilib yuboradi; vaqtinchalik xatoda qayta urinadi."""
    global _poll_last
    from urllib.parse import quote
    url = f"https://image.pollinations.ai/prompt/{quote(prompt)}"
    async with _poll_lock:
        for n in range(1, attempts + 1):
            wait = _poll_last + POLL_GAP - time.monotonic()
            if _poll_last and wait > 0:
                await asyncio.sleep(wait)
            async with httpx.AsyncClient(timeout=120, follow_redirects=True) as c:
                try:
                    r = await c.get(url, params={"width": 1280, "height": 720, "nologo": "true", "model": "flux"})
                finally:
                    _poll_last = time.monotonic()
            if r.status_code in (402, 429, 500, 502, 503) and n < attempts:
                log.info("Pollinations band (%s), qayta urinish %d/%d", r.status_code, n + 1, attempts)
                continue
            if r.status_code != 200:
                raise RuntimeError(f"Pollinations {r.status_code}: {r.text[:200]}")
            if not r.headers.get("content-type", "").startswith("image/"):
                raise RuntimeError("Pollinations rasm qaytarmadi")
            return r.content
    return None


async def gen_openai(prompt: str, s: dict) -> bytes | None:
    if not s["openai_api_key"]:
        raise RuntimeError("OpenAI API kaliti sozlanmagan")
    client = AsyncOpenAI(api_key=s["openai_api_key"])
    r = await client.images.generate(
        model=s["image_model"],
        prompt=prompt,
        size="1536x1024",
        n=1,
    )
    item = r.data[0]
    if getattr(item, "b64_json", None):
        return base64.b64decode(item.b64_json)
    if getattr(item, "url", None):
        return await download(item.url)
    return None


async def download(url: str) -> bytes | None:
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
            r = await c.get(url)
            r.raise_for_status()
            return r.content
    except Exception as exc:
        log.warning("Rasm yuklab bo'lmadi %s: %s", url, exc)
        return None


def apply_logo(data: bytes, s: dict, crop: bool = True) -> bytes:
    """crop=True — 16:9 ga kesadi; False — o'z nisbatida qoldiradi (qo'lda yuklangan rasm)."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    if crop:
        img = ImageOps.fit(img, SIZE, Image.LANCZOS)
    else:
        img.thumbnail((1920, 1920), Image.LANCZOS)
    logo_file = store.logo_path() if store.current_channel.get() else None
    if s.get("logo_enabled") and logo_file and logo_file.exists():
        logo = Image.open(logo_file).convert("RGBA")
        lw = max(16, int(img.width * float(s["logo_scale"])))
        lh = max(1, int(logo.height * lw / logo.width))
        logo = logo.resize((lw, lh), Image.LANCZOS)
        opacity = max(0.0, min(1.0, float(s["logo_opacity"])))
        if opacity < 1:
            alpha = logo.getchannel("A").point(lambda p: int(p * opacity))
            logo.putalpha(alpha)
        m = int(img.width * float(s["logo_margin"]))
        img.paste(logo, (img.width - lw - m, img.height - lh - m), logo)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


async def page_image(page_url: str) -> str | None:
    """Maqola sahifasidagi asosiy rasm (og:image) — RSS'da rasm bo'lmaganda."""
    def _find():
        raw = trafilatura.fetch_url(page_url)
        meta = trafilatura.extract_metadata(raw) if raw else None
        return meta.image if meta else None

    try:
        return await asyncio.to_thread(_find)
    except Exception as exc:
        log.warning("Maqola rasmi topilmadi %s: %s", page_url, exc)
        return None


FONT = Path(__file__).parent / "assets" / "Manrope.ttf"
# Shriftda o'zbek kirillining қ, ғ, ҳ harflari yo'q — bunday sarlavha lotinga o'giriladi
CYR = dict(zip("абвгдёжзийклмнопрстуфхцчшъэюяўқғҳеыь", (
    "a b v g d yo j z i y k l m n o p r s t u f x ts ch sh ’ e yu ya o‘ q g‘ h e i").split() + [""]))


def card_title(text: str) -> str:
    """Emoji va shriftda yo'q belgilarsiz sarlavha."""
    text = text.translate(str.maketrans({"ʻ": "‘", "ʼ": "’", "`": "‘", "\u00a0": " "}))
    if re.search("[қғҳ]", text, re.I):
        text = "".join(
            (CYR[c.lower()].capitalize() if c.isupper() else CYR[c]) if c.lower() in CYR else c for c in text
        )
    text = "".join(c for c in text if c <= "\u04ff" or c in "‘’“”„–—…№₽€•")
    return re.sub(r"\s+", " ", text).strip()


def card_font(size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_axes([weight])
    return f


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        if lines and font.getlength(f"{lines[-1]} {word}") <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


def shade(background: bytes) -> Image.Image:
    """AI fon: yuqorisi ochiq qoladi, sarlavha turadigan pasti to'q ko'kka o'tadi."""
    img = ImageOps.fit(Image.open(io.BytesIO(background)).convert("RGB"), SIZE, Image.LANCZOS)
    mean = ImageStat.Stat(img.convert("L")).mean[0]  # model ko'pincha qorong'i chizadi
    img = ImageEnhance.Brightness(img).enhance(max(1.0, min(1.7, 120 / max(mean, 1))))
    ramp = Image.new("L", (1, SIZE[1]))
    for y in range(SIZE[1]):
        k = max(0.0, min(1.0, (y / SIZE[1] - 0.34) / 0.36))
        ramp.putpixel((0, y), int(255 * (0.84 * k * k * (3 - 2 * k))))
    return Image.composite(Image.new("RGB", SIZE, "#010733"), img, ramp.resize(SIZE))


def brand_card(title: str = "", channel: str = "", background: bytes | None = None) -> bytes:
    """Mazmunga mos (yoki ko'k) fonda yangilik sarlavhasi. Sarlavha bo'lmasa — markazda kanal logosi."""
    glow = Image.new("RGB", SIZE, "#010733")
    d = ImageDraw.Draw(glow)
    d.ellipse((620, -420, 1560, 420), fill="#0f3fe0")
    d.ellipse((-420, 430, 420, 1120), fill="#0a2fc4")
    img = shade(background) if background else glow.filter(ImageFilter.GaussianBlur(150))
    d = ImageDraw.Draw(img)
    title = card_title(title)
    if title:
        x, width, top, bottom = 84, 1112, 84, 556  # pastki qism — kanal nomi va logo uchun
        if background:  # rasm ko'rinishi uchun sarlavha pastda va ixchamroq
            top = 300
        for size in range(64 if background else 92, 35, -4):
            font = card_font(size, 800)
            lines = wrap(title, font, width)
            step = round(size * 1.2)
            if len(lines) <= 5 and len(lines) * step <= bottom - top and max(map(font.getlength, lines)) <= width:
                break
        else:  # juda uzun — sig'adigan qatorgacha qisqartiramiz
            lines = lines[:min(5, (bottom - top) // step)]
            while lines[-1] and font.getlength(lines[-1] + "…") > width:
                lines[-1] = lines[-1][:-1].rstrip()
            lines[-1] += "…"
        y = bottom - len(lines) * step if background else top + (bottom - top - len(lines) * step) // 2
        for i, line in enumerate(lines):
            d.text((x, y + i * step), line, font=font, fill="#ffffff")
        d.text((x, 632), card_title(channel), font=card_font(34, 700), fill="#8fc2ff", anchor="lm")
    elif store.current_channel.get() and store.logo_path().exists():
        logo = Image.open(store.logo_path()).convert("RGBA")
        logo.thumbnail((420, 420), Image.LANCZOS)
        img.paste(logo, ((SIZE[0] - logo.width) // 2, (SIZE[1] - logo.height) // 2), logo)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=95, subsampling=0)
    return out.getvalue()


async def build_card(prompt: str, title: str, s: dict, background: bytes | None = None) -> tuple[bytes, bytes | None]:
    """(kartochka, ishlatilgan fon). Fon yaratilmasa yoki buzuq bo'lsa — oddiy ko'k fon."""
    if background is None and prompt and s["card_background"] == "ai":
        background = await generate(prompt, s, CARD_STYLE)
    if background:
        try:
            return await asyncio.to_thread(brand_card, title, s["channel_name"], background), background
        except Exception as exc:
            log.warning("Kartochka foni yaroqsiz: %s", exc)
    return await asyncio.to_thread(brand_card, title, s["channel_name"]), None


def folder() -> str:
    """Joriy kanal rasmlari papkasi (MEDIA_DIR ichida): c{kanal}."""
    name = f"c{store.need_channel()}"
    (MEDIA_DIR / name).mkdir(parents=True, exist_ok=True)
    return name


def saved_background(image_file: str | None) -> bytes | None:
    p = Path(image_file) if image_file else None
    path = MEDIA_DIR / p.parent / f"bg_{p.stem}.img" if p else None
    return path.read_bytes() if path and path.exists() else None


async def build_image(prompt: str, fallback_url: str | None, page_url: str | None = None, title: str = "",
                      background: bytes | None = None) -> str:
    """Kartochka yoki: AI rasm -> RSS rasmi -> maqola rasmi -> ko'k kartochka. Logoni qo'yib, fayl nomini qaytaradi."""
    s = await store.get_all()
    d = MEDIA_DIR / folder()
    name = uuid.uuid4().hex
    data = final = None

    async def from_ai():
        return await generate(prompt, s) if s["images_enabled"] else None

    async def from_rss():
        return await download(fallback_url) if fallback_url else None

    async def from_page():
        url = await page_image(page_url) if page_url else None
        return await download(url) if url else None

    card = s["images_enabled"] and s["image_provider"] == "card"
    for source in () if card else (from_ai, from_rss, from_page):
        data = await source()
        if not data:
            continue
        try:
            final = await asyncio.to_thread(apply_logo, data, s)
            break
        except Exception as exc:  # buzuq yoki rasm bo'lmagan fayl — keyingi manbaga o'tamiz
            log.warning("Rasm yaroqsiz (%s): %s", source.__name__, exc)
    if final is None:
        data, used = await build_card(prompt if card else "", title, s, background if card else None)
        # Sarlavhasiz kartochkada logo markazda turadi, burchakka ikkinchisi kerak emas
        final = await asyncio.to_thread(apply_logo, data, s if card_title(title) else {**s, "logo_enabled": False})
        if used:
            (d / f"bg_{name}.img").write_bytes(used)  # sarlavha o'zgarsa, fon qayta chizilmaydi
    (d / f"raw_{name}.img").write_bytes(data)
    (d / f"{name}.jpg").write_bytes(final)
    return f"{d.name}/{name}.jpg"


async def save_upload(data: bytes, with_logo: bool) -> str:
    s = await store.get_all()
    final = await asyncio.to_thread(apply_logo, data, {**s, "logo_enabled": with_logo}, False)
    name = f"{folder()}/{uuid.uuid4().hex}.jpg"
    (MEDIA_DIR / name).write_bytes(final)
    return name


def sample_raw() -> bytes:
    """Logo preview uchun: oxirgi xom rasm yoki gradient."""
    own = MEDIA_DIR / f"c{store.current_channel.get()}"
    raws = sorted(own.glob("raw_*.img") if own.is_dir() else [], key=lambda p: p.stat().st_mtime, reverse=True)
    if raws:
        return raws[0].read_bytes()
    img = Image.linear_gradient("L").resize(SIZE).convert("RGB")
    img = ImageOps.colorize(img.convert("L"), "#1e3a5f", "#7fa7c9")
    out = io.BytesIO()
    img.save(out, "JPEG")
    return out.getvalue()
