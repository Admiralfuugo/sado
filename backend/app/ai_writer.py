"""AI (Gemini yoki Claude) yordamida baholash, qayta yozish va so'rovnoma tuzish."""
import json
import re

import httpx
from anthropic import AsyncAnthropic

from . import store
from .uzlatin import to_latin

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

EDITOR = (
    "Sen O'zbekistondagi mashhur Telegram yangiliklar kanalining bosh muharririsan. "
    "Auditoriya: O'zbekiston aholisi. Faqat o'zbek tilida, amaldagi lotin yozuvida yozasan. "
    "Asl matn kirillda, rus tilida yoki yangi lotin harflarida (ş, ç, ğ, õ, ö) bo'lsa ham, sen doim sh, ch, g‘, o‘ "
    "deb yozasan; kirill harflarini va ş, ç, ğ, õ, ö harflarini ishlatmaysan. "
    "Faktlarga qat'iy sodiq qolasan: manbada yo'q ma'lumotni o'ylab topmaysan. "
    "Uslubing: qisqa, aniq, jonli, clickbait'siz. Javobni faqat so'ralgan JSON formatida berasan."
)


async def ask(prompt: str, max_tokens: int = 1500) -> str:
    s = await store.get_all()
    if s.get("text_provider", "gemini") == "gemini":
        return await ask_gemini(prompt, max_tokens, s)
    return await ask_claude(prompt, max_tokens, s)


async def ask_gemini(prompt: str, max_tokens: int, s: dict) -> str:
    if not s["gemini_api_key"]:
        raise RuntimeError("Gemini API kaliti sozlanmagan")
    body = {
        "systemInstruction": {"parts": [{"text": EDITOR}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        # Fikrlash (thinking) tokenlari ham shu limitdan olinadi, shuning uchun zaxira bilan
        "generationConfig": {"maxOutputTokens": max_tokens * 4, "temperature": 0.7,
                             "responseMimeType": "application/json"},
    }
    async with httpx.AsyncClient(timeout=90) as c:
        r = await c.post(GEMINI_URL.format(model=s["gemini_model"]), json=body,
                         headers={"x-goog-api-key": s["gemini_api_key"]})
    if r.status_code != 200:
        raise RuntimeError(f"Gemini xatosi {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        raise RuntimeError(f"Gemini bo'sh javob qaytardi: {str(data)[:300]}")
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


async def ask_claude(prompt: str, max_tokens: int, s: dict) -> str:
    if not s["anthropic_api_key"]:
        raise RuntimeError("Anthropic API kaliti sozlanmagan")
    client = AsyncAnthropic(api_key=s["anthropic_api_key"])
    msg = await client.messages.create(
        model=s["anthropic_model"],
        max_tokens=max_tokens,
        system=EDITOR,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if b.type == "text")


def parse_json(text: str):
    m = re.search(r"[\{\[].*[\}\]]", text, re.S)
    if not m:
        raise ValueError("AI javobida JSON topilmadi")
    return json.loads(m.group(0))


async def score_titles(items: list[tuple[int, str]]) -> dict[int, int]:
    lines = "\n".join(f"{i}. {t}" for i, t in items)
    prompt = (
        "Quyidagi yangilik sarlavhalarini O'zbekiston auditoriyasi uchun muhimligi va "
        "qiziqarliligi bo'yicha 1 dan 10 gacha baholang. Reklama, PR, sport natijalari ro'yxati, "
        "juda tor mahalliy yoki ahamiyatsiz xabarlarga past ball bering. Bir xil voqea haqidagi "
        "takroriy sarlavhalardan faqat bittasiga yuqori ball bering.\n"
        'Faqat JSON qaytaring: {"<raqam>": ball, ...}\n\n' + lines
    )
    data = parse_json(await ask(prompt, 800))
    out: dict[int, int] = {}
    for k, v in data.items():
        try:
            out[int(k)] = int(v)
        except (TypeError, ValueError):
            pass
    return out


IMAGE_RULES = (
    "ingliz tilida, 1-2 gaplik sahna tavsifi. Sahna aynan shu xabarning asosiy predmeti yoki harakatini ko'rsatsin "
    "(masalan, aeroportda oltin olib chiqish haqida bo'lsa: airport security X-ray scanner revealing gold powder in a "
    "suitcase). Tavsifni bitta yirik, darrov taniladigan asosiy buyum yoki harakatdan boshlang, yorug' kunduzgi sahna bo'lsin; umumiy ofis, shahar manzarasi, globus yoki grafiklardan qoching, "
    "agar xabar aynan ular haqida bo'lmasa. Rasmda matn, yozuv, logotip yoki bayroq bo'lmasin; real shaxslar tanib "
    "bo'ladigan qilib tasvirlanmasin; zo'ravonlik yoki qon bo'lmasin."
)


RUBRIC = {"Jamiyat": "👥", "Huquq": "⚖️", "Ogohlik": "⚠️", "Iqtisod": "💰", "Siyosat": "🏛", "Dunyo": "🌍",
          "Sport": "🏆", "Texnologiya": "💻", "Salomatlik": "🏥", "Talim": "🎓", "Ob_havo": "🌤", "Madaniyat": "🎭"}
RUBRICS = ", ".join(f"{e} {k.replace('_', '-')}" for k, e in RUBRIC.items())
TAGS = ", ".join(RUBRIC).replace("Ob_havo", "ObHavo")


async def write_post(title: str, text: str, source: str) -> dict:
    prompt = f"""Quyidagi yangilikni Telegram kanal uchun o'zbek tilida qayta yozing.

Talablar:
- "title": mavzu emojisi bilan boshlanadigan qisqa, jozibali sarlavha (90 belgigacha). Emoji faqat shu ro'yxatdan,
  mavzuga qarab: {RUBRICS}. Juda shoshilinch, favqulodda xabar bo'lsa: 🔴.
- "body": 2-3 qisqa xatboshi, jami 550 belgigacha. Eng muhim fakt birinchi o'rinda.
- Matnda yangilik olingan sayt yoki kanal nomini, "manba" so'zini, havola, @username va obunaga chaqiriqni yozmang.
  Bayonot bergan shaxs yoki idora (masalan, vazirlik) esa fakt sifatida qoladi.
- "hashtags": 1-2 ta hashtag, # belgisiz. Birinchisi albatta rubrika: {TAGS}.
  Ikkinchisi ixtiyoriy: shu xabarning aniq nomi bitta so'z bilan (shahar, shaxs, voqea), umumiy so'z emas.
- "image_prompt": {IMAGE_RULES}

Qayerdan olingan (postda yozilmaydi): {source}
Asl sarlavha: {title}
Asl matn:
{text[:4000]}

Faqat JSON: {{"title": "...", "body": "...", "hashtags": ["..."], "image_prompt": "..."}}"""
    d = parse_json(await ask(prompt, 1200))
    d["title"], d["body"] = to_latin(d.get("title")), to_latin(d.get("body"))
    d["hashtags"] = [to_latin(t) for t in d.get("hashtags") or []]
    return d


async def image_prompt_for(text: str) -> str:
    """Qo'lda yozilgan post yoki tavsifdan inglizcha rasm prompti."""
    prompt = (
        "Quyidagi matn uchun rasm tavsifini yozing: " + IMAGE_RULES + "\n\nMatn:\n" + text[:2000] + '\n\nFaqat JSON: {"image_prompt": "..."}'
    )
    return str(parse_json(await ask(prompt, 300)).get("image_prompt", ""))


async def make_poll(titles: list[str]) -> dict:
    lines = "\n".join(f"- {t}" for t in titles)
    prompt = f"""Bugungi yangiliklar asosida kanal auditoriyasini faollashtirish uchun bitta
interaktiv post tuzing. Ikki turdan birini tanlang:
- "quiz": bugungi yangiliklar bo'yicha bilim savoli (bitta to'g'ri javob);
- "regular": fikr so'rovnomasi (to'g'ri javob yo'q).

Talablar: savol 200 belgigacha, 2-4 variant (har biri 90 belgigacha),
quiz uchun "correct_index" (0 dan) va "explanation" (180 belgigacha).

Bugungi yangiliklar:
{lines}

Faqat JSON: {{"type": "quiz|regular", "question": "...", "options": ["..."], "correct_index": 0, "explanation": "..."}}"""
    data = parse_json(await ask(prompt, 600))
    data["options"] = [to_latin(o)[:100] for o in data.get("options", [])][:10]
    data["question"] = to_latin(data.get("question"))[:300]
    if data.get("explanation"):
        data["explanation"] = to_latin(data["explanation"])
    if len(data["options"]) < 2:
        raise ValueError("So'rovnoma variantlari yetarli emas")
    return data
