"""Prescription reader: photo/PDF -> list of items with a matched brand and a needs_check flag.

Pipeline (HeyDoc-style tiers, plus cross-checks):
  1. Render pages (PyMuPDF for PDFs).
  2. Readers: 1-2 Gemini vision models transcribe each Rx line as written (structured JSON + line boxes).
     docTR runs locally in parallel as an independent, non-guessing letter reader.
  3. Drug list: every reading is fuzzy-matched to ~246k Indian brands -> candidate shortlist.
  4. Verifier: a Gemini model looks at the zoomed crop of the line and picks a candidate (or NONE).
  5. Flags: any disagreement (readers, verifier, docTR, weak match) sets needs_check with reasons.
Nothing here decides alone: needs_check items go to the student, Rx items to the pharmacist.
"""
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
from typing import Literal

import numpy as np
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel, Field
from rapidfuzz import fuzz

from .drugs import FORMS, DrugIndex, index, norm

READERS = [m for m in os.environ.get("RX_READERS", "gemini-3.6-flash,gemini-3.5-flash").split(",") if m]
VERIFIER = os.environ.get("RX_VERIFIER", "gemini-3.6-flash")
CACHE = os.environ.get("RX_CACHE_DIR")  # experiments only: reuse identical Gemini calls across runs
TRIES = 6
_slots = asyncio.Semaphore(int(os.environ.get("RX_PARALLEL", "4")))  # free-tier keys have low requests-per-minute


class Item(BaseModel):
    line_text: str = Field(description="The whole handwritten line, letter by letter as written.")
    name_as_read: str = Field(description="Medicine or product name with its strength, copied letter by letter as the ink looks. Do not correct it to a drug you know.")
    alternatives: list[str] = Field(description="Other plausible readings of the name when letters are unclear. Empty if clear.")
    unclear: bool
    form: str = Field(description="tablet, capsule, syrup, ointment, cream, drops, solution, injection, powder, other, or empty")
    frequency: str
    duration: str
    instructions: str
    category: Literal["buy", "done_in_clinic", "continue_previous", "advice"]
    kind: Literal["drug", "non_drug", "none"]
    box_2d: list[int] = Field(description="Box around the whole line: [ymin, xmin, ymax, xmax], each 0-1000.")


class Reading(BaseModel):
    items: list[Item]


class Verdict(BaseModel):
    line: int = Field(description="The line number given before the image.")
    letters_seen: str = Field(description="The medicine name spelled out letter by letter as it appears in the ink.")
    choice: str = Field(description="Exactly one candidate name copied from the list, or NONE.")
    confidence: Literal["high", "medium", "low"]


class Verdicts(BaseModel):
    lines: list[Verdict]


READ_PROMPT = """You are helping a pharmacist read a doctor's handwritten prescription from India.
List every treatment or instruction line (usually under Rx). Skip the letterhead, patient details, complaints, diagnosis, dates and signature.
Rules:
- name_as_read: copy the letters you actually see, including the strength (e.g. "Levoflox 500"). Do NOT replace the word with a drug you know when the letters differ. Similar real brands differ by one letter (Levoflox / Levofox, Mupimet / Mupinet).
- If any letter is uncertain set unclear=true and list alternatives.
- Abbreviations: Tab, Cap, Syp, Oint, Inj; OD once daily, BD twice, TDS thrice, HS bedtime, SOS when needed, 1-0-1 = morning-afternoon-night.
- category: buy = to purchase; done_in_clinic = dressing, procedure or injection given at the clinic; continue_previous = "continue previous/same medicines" without names; advice = rest, fluids, diet, review, tests.
- kind: drug = a medicine; non_drug = sunscreen, soap, face wash, bandage, device; none = advice.
- box_2d: tight box around the whole line, [ymin, xmin, ymax, xmax] normalised to 0-1000."""

VERIFY_PROMPT = """Each numbered image below is one handwritten line from a doctor's prescription, followed by its candidate list.
For every line:
1. Find the medicine name and spell out the letters you see in letters_seen.
2. Choose the candidate whose spelling matches the ink letter by letter. Candidates can differ by a single letter, so compare carefully (count the letters; check l/f/t, n/m/ri, c/e, o/a). The strength written next to the name helps pick the variant.
3. If no candidate matches the ink, answer NONE. Do not pick a candidate just because it is a common drug.
Return one entry per line number."""

_client = None


def client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _jpeg(img: Image.Image, q: int = 90) -> bytes:
    b = io.BytesIO()
    img.convert("RGB").save(b, "JPEG", quality=q)
    return b.getvalue()


class QuotaError(RuntimeError):
    pass


async def _gemini(model: str, parts: list[str | bytes], schema: type[BaseModel]) -> BaseModel:
    """parts: prompt strings and JPEG bytes, in order."""
    h = hashlib.sha256((model + schema.__name__).encode())
    for x in parts:
        h.update(x if isinstance(x, bytes) else x.encode())
    key = h.hexdigest()
    path = Path(CACHE) / f"{key}.json" if CACHE else None
    if path and path.exists():
        return schema.model_validate_json(path.read_text())
    for attempt in range(TRIES):
        try:
            async with _slots:
                r = await client().aio.models.generate_content(
                    model=model, contents=[types.Part.from_bytes(data=x, mime_type="image/jpeg") if isinstance(x, bytes) else x for x in parts],
                    config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema))
            out = schema.model_validate_json(r.text)
            break
        except Exception as e:  # transient 429/503: back off (5s..80s); anything else fails fast
            if "PerDay" in str(e):  # daily free-tier cap: retrying won't help until tomorrow
                raise QuotaError(f"{model}: daily Gemini quota used up (free tier). Enable billing or switch RX_READERS/RX_VERIFIER.") from e
            if attempt == TRIES - 1 or not any(c in str(e)[:40] for c in ("429", "500", "503", "504")):
                raise
            await asyncio.sleep(5 * 2 ** min(attempt, 4))
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(out.model_dump_json())
    return out


def load_pages(path: str | Path, dpi: int = 200) -> list[Image.Image]:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        import fitz
        with fitz.open(path) as doc:
            return [Image.frombytes("RGB", (p.width, p.height), p.samples)
                    for p in (pg.get_pixmap(dpi=dpi) for pg in doc)]
    return [Image.open(path).convert("RGB")]


_doctr = None


def doctr_words(img: Image.Image) -> list[dict]:
    """docTR words with centres in 0-1000 page coordinates (local, free, no guessing)."""
    global _doctr
    if _doctr is None:
        from doctr.models import ocr_predictor
        _doctr = ocr_predictor(pretrained=True)
    page = _doctr([np.array(img)]).pages[0]
    out = []
    for block in page.blocks:
        for line in block.lines:
            for w in line.words:
                (x0, y0), (x1, y1) = w.geometry
                out.append({"text": w.value, "conf": w.confidence, "x": (x0 + x1) * 500, "y": (y0 + y1) * 500})
    return out


def _crop(img: Image.Image, box: list[int]) -> bytes:
    y0, x0, y1, x1 = box
    W, H = img.size
    h = max(y1 - y0, 20)
    y0, y1 = max(0, y0 - .6 * h), min(1000, y1 + .6 * h)
    x0, x1 = max(0, x0 - 30), min(1000, x1 + 30)
    c = img.crop((int(x0 * W / 1000), int(y0 * H / 1000), int(x1 * W / 1000), int(y1 * H / 1000)))
    if c.height < 200:  # zoom small crops so the model sees the strokes
        c = c.resize((int(c.width * 200 / c.height), 200), Image.LANCZOS)
    return _jpeg(c, 95)


def _iou(a: list[int], b: list[int]) -> float:
    if len(a) != 4 or len(b) != 4:
        return 0.0
    iy = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    ix = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _stem(name: str) -> str:
    k = norm(name)
    return k.split()[0] if k else ""


def _same_line(item: Item, others: list[Item]) -> Item | None:
    best = max(others, key=lambda o: _iou(item.box_2d, o.box_2d), default=None)
    if best and _iou(item.box_2d, best.box_2d) > .2:
        return best
    best = max(others, key=lambda o: fuzz.ratio(item.line_text.lower(), o.line_text.lower()), default=None)
    return best if best and fuzz.ratio(item.line_text.lower(), best.line_text.lower()) > 60 else None


def _prepare(item: Item, peers: list[Item], ix: DrugIndex) -> dict:
    form = FORMS.get(item.form.lower().strip().rstrip("s"), FORMS.get(item.form.lower().strip()))
    rec = {"name_as_read": item.name_as_read, "line": item.line_text, "form": form, "frequency": item.frequency,
           "duration": item.duration, "instructions": item.instructions, "category": item.category,
           "box": item.box_2d, "matched_brand": None, "composition": None, "schedule": None,
           "candidates": [], "reasons": [], "needs_check": False}
    ctx = {"rec": rec, "item": item, "cands": [], "reader_stems": set()}
    if item.category != "buy" or item.kind == "none":
        return ctx
    if item.kind == "non_drug":
        rec["schedule"] = "non_drug"
        rec["needs_check"] = item.unclear
        rec["reasons"] = ["unclear_letters"] if item.unclear else []
        return ctx
    pool: dict[str, dict] = {}
    for q in [item.name_as_read, *item.alternatives] + [x for p in peers for x in (p.name_as_read, *p.alternatives)]:
        for c in ix.candidates(q, 6, form):
            if c["key"] not in pool or pool[c["key"]]["score"] < c["score"]:
                pool[c["key"]] = c
    ctx["cands"] = sorted(pool.values(), key=lambda c: -c["score"])[:8]
    rec["candidates"] = [c["name"] for c in ctx["cands"][:4]]
    ctx["reader_stems"] = {_stem(top[0]["name"]) for r in [item, *peers] if (top := ix.candidates(r.name_as_read, 1, form))}
    ctx["drug"] = True
    return ctx


def _finalize(ctx: dict, verdict: Verdict | None, words: list[dict]) -> dict:
    rec, item, cands, reader_stems = ctx["rec"], ctx["item"], ctx["cands"], ctx["reader_stems"]
    if not ctx.get("drug"):
        return rec
    reasons, pick = [], None
    if verdict:
        ch = verdict.choice.strip().lower()
        pick = next((c for c in cands if c["name"].lower() == ch), None) or \
            next((c for c in cands if ch and fuzz.ratio(c["name"].lower(), ch) >= 95), None)
        rec["letters_seen"] = verdict.letters_seen
        if verdict.confidence != "high":
            reasons.append(f"verifier_{verdict.confidence}")
        if pick is None and ch != "none":
            reasons.append("verifier_off_list")
    elif cands:
        reasons.append("not_verified")
    if pick is None and cands and cands[0]["score"] >= 95 and len(reader_stems) == 1:
        pick = cands[0]  # readers agree on an exact brand; verifier abstained
    if pick is None:
        reasons.append("no_confident_match")
    else:
        if pick["score"] < 85:
            reasons.append("weak_match")
        if len(reader_stems) > 1:
            reasons.append("readers_disagree")
        elif reader_stems and _stem(pick["name"]) not in reader_stems:
            reasons.append("verifier_overrode_readers")
        # docTR: if its letters on this line clearly favour a different candidate, flag it
        y0, x0, y1, x1 = item.box_2d if len(item.box_2d) == 4 else (0, 0, 0, 0)
        near = [w["text"] for w in words if y0 - 10 <= w["y"] <= y1 + 10 and x0 - 10 <= w["x"] <= x1 + 10 and len(w["text"]) >= 4]
        if near:
            sim = lambda c: max(fuzz.ratio(t.lower(), _stem(c["name"])) for t in near)
            alt = max(cands, key=sim)
            if _stem(alt["name"]) != _stem(pick["name"]) and sim(alt) >= 80 and sim(alt) - sim(pick) >= 15:
                reasons.append(f"doctr_suggests:{alt['name']}")
        if item.unclear and (verdict is None or verdict.confidence != "high"):
            reasons.append("unclear_letters")
        rec.update(matched_brand=pick["name"], composition=pick["composition"],
                   schedule=DrugIndex.schedule(pick["composition"]), form=rec["form"] or pick["form"])
    rec["reasons"] = reasons
    rec["needs_check"] = bool(reasons)
    return rec


async def _verify(img: Image.Image, ctxs: list[dict]) -> dict[int, Verdict]:
    """One Gemini call per page: every drug line's zoomed crop + its own candidate list."""
    todo = [(n, c) for n, c in enumerate(ctxs) if c["cands"] and len(c["item"].box_2d) == 4]
    if not todo:
        return {}
    parts: list[str | bytes] = [VERIFY_PROMPT]
    for n, c in todo:
        parts += [f"Line {n}:", _crop(img, c["item"].box_2d), "Candidates for line %d:\n" % n + "\n".join(f"- {x['name']}" for x in c["cands"])]
    out = await _gemini(VERIFIER, parts, Verdicts)
    return {v.line: v for v in out.lines}


async def read_prescription(path: str | Path, readers: list[str] | None = None, use_doctr: bool = True) -> dict:
    readers = readers or READERS
    ix = index()
    items_out = []
    for page_no, img in enumerate(load_pages(path)):
        jpg = _jpeg(img)
        doctr_task = asyncio.to_thread(doctr_words, img) if use_doctr else asyncio.sleep(0, [])
        *reads, words = await asyncio.gather(*(_gemini(m, [jpg, READ_PROMPT], Reading) for m in readers), doctr_task)
        primary, others = reads[0].items, [r.items for r in reads[1:]]
        ctxs = [_prepare(it, [p for o in others if (p := _same_line(it, o))], ix) for it in primary]
        verdicts = await _verify(img, ctxs)
        recs = [_finalize(c, verdicts.get(n), words) for n, c in enumerate(ctxs)]
        for r in recs:
            r["page"] = page_no
        items_out += recs
    return {"items": items_out, "readers": readers, "verifier": VERIFIER, "doctr": use_doctr}


if __name__ == "__main__":  # python -m backend.rx.pipeline <file>
    import sys
    print(json.dumps(asyncio.run(read_prescription(sys.argv[1])), indent=1, ensure_ascii=False))
