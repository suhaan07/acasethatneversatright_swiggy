"""Prescription reader: photo/PDF -> medicines with a matched brand and a needs_check flag.

OCR is HeyDoc's tiered chain (ported from digitaltwinchallenge/backend/twin/documents/ocr.py):
  1. PDF with a real text layer             -> PyMuPDF text
  2. Photo / scanned PDF                    -> HeyDoc preprocessing -> docTR (local, free)
  3. docTR unsure (conf < 0.80) or garbled  -> Gemini Vision transcription (only with GEMINI_API_KEY)
Then each line is matched against ~246k Indian brands (drugs.py). Nothing decides alone:
needs_check items go to the student, Rx items to the pharmacist.
"""
import asyncio
import io
import json
import os
import re
import time
from pathlib import Path

from .drugs import FORMS, form_of, index, norm

DIGITAL_CHAR_THRESHOLD = 50
DOCTR_CONF_THRESHOLD = 0.80
DOCTR_MIN_CHARS = 20
GEMINI_MODEL = os.environ.get("RX_GEMINI_MODEL", "gemini-3.5-flash")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}
OCR_PROMPT = (
    "This is a doctor's prescription from India. Transcribe ALL text exactly as written, including handwriting, "
    "one output line per written line. Do not interpret, correct or summarise. Copy medicine names letter by letter "
    "even if they look misspelt. For uncertain handwritten words wrap your best guess in [brackets]."
)


class QuotaError(RuntimeError):
    pass


# ---------- OCR tiers (HeyDoc) ----------

def _pdf_layer(path: Path) -> str:
    if path.suffix.lower() != ".pdf":
        return ""
    import pymupdf
    with pymupdf.open(str(path)) as doc:
        text = "\n".join(p.get_text("text") for p in doc).strip()
    return text if len(text) >= DIGITAL_CHAR_THRESHOLD else ""


def looks_like_garbage(text: str) -> bool:
    """docTR can be confidently wrong on rotated photos: mostly 1-2 character 'words'."""
    tokens = text.split()
    return not tokens or sum(len(t) <= 2 for t in tokens) / len(tokens) > 0.5


_doctr_model = None


def _doctr(path: Path) -> tuple[str, float]:
    global _doctr_model
    from doctr.io import DocumentFile
    from doctr.models import ocr_predictor
    from .preprocessing import AutoAdaptiveConfig, preprocess_for_ocr
    if _doctr_model is None:
        _doctr_model = ocr_predictor(pretrained=True)
    prepped = preprocess_for_ocr(path, cfg=AutoAdaptiveConfig())
    try:
        if prepped:
            doc = DocumentFile.from_images([str(p) for p in prepped])
        else:  # preprocessing failed: OCR the original
            doc = DocumentFile.from_pdf(str(path)) if path.suffix.lower() == ".pdf" else DocumentFile.from_images([str(path)])
        lines, confs = [], []
        for page in _doctr_model(doc).pages:
            for block in page.blocks:
                for line in block.lines:
                    lines.append(" ".join(w.value for w in line.words))
                    confs.extend(w.confidence for w in line.words)
    finally:
        for p in prepped:  # cleaned-up copies of the prescription: never keep them
            p.unlink(missing_ok=True)
    return "\n".join(lines).strip(), (sum(confs) / len(confs) if confs else 0.0)


def _images(path: Path):
    from PIL import Image
    if path.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(str(path)) as doc:
            for page in doc:
                pix = page.get_pixmap(matrix=pymupdf.Matrix(200 / 72, 200 / 72))
                yield Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    else:
        yield Image.open(str(path)).convert("RGB")


def _gemini(path: Path) -> str | None:
    """None when no key. Raises QuotaError on the free tier's daily cap (retrying won't help)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key)
    pages = []
    for img in _images(path):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        text = ""
        for attempt in range(3):
            try:
                r = client.models.generate_content(model=GEMINI_MODEL, contents=[
                    types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"), OCR_PROMPT])
                text = (r.text or "").strip()
                break
            except Exception as e:
                if "PerDay" in str(e):
                    raise QuotaError(f"{GEMINI_MODEL}: daily Gemini quota used up (free tier). Enable billing or set RX_GEMINI_MODEL.") from e
                if attempt < 2:
                    time.sleep((attempt + 1) * 5)
        pages.append(text)
    return "\n".join(pages)


def extract_text(path: Path) -> dict:
    notes: list[str] = []
    layer = _pdf_layer(path)
    if layer:
        return {"text": layer, "method": "pymupdf", "confidence": 1.0, "notes": notes}
    text, conf = _doctr(path)
    method = "doctr"
    if len(text) < DOCTR_MIN_CHARS or conf < DOCTR_CONF_THRESHOLD or looks_like_garbage(text):
        method = "doctr_fallback"
        notes.append(f"docTR unsure (confidence {conf:.2f})")
        g = _gemini(path)
        if g is None:
            notes.append("Gemini not configured (add GEMINI_API_KEY to .env); using docTR's reading")
        elif len(g.strip()) > len(text.strip()):
            text, method = g, "gemini"
    return {"text": text, "method": method, "confidence": round(conf, 3), "notes": notes}


# ---------- text -> medicines ----------

RX_MARK = re.compile(r"^\s*(?:rx|r/x|℞)\b[\s:.]*", re.I)
NUM = re.compile(r"^\s*\d+\s*[a-z]?\s*[.,)]?\s+|^\s*\d+\s*[.,)]")  # "1. " "2a " "3, " "3.Syp" (OCR mangles numbering)
FORM_PREFIX = re.compile(r"^(tablet|tabs|taba|tab|capsule|caps|cap|syrup|syp|susp|inj|oint|cream|gel|drops|drop|lotion|sachet)", re.I)
BULLET = re.compile(r"^[A-Za-z]\s+(?=[A-Za-z]{3})")  # a dash bullet that OCR read as a stray letter: "i Review", "L Steam"
SCHED = re.compile(r"(?<!\d)[0-2]\s*-\s*[0-2]\s*-\s*[0-2](?!\d)")
FREQ = re.compile(r"\b(od|bd|bid|tds|tid|qid|hs|sos|stat|once daily|twice daily|thrice daily)\b", re.I)
DUR = re.compile(r"(?:(?<![a-z])x|\bfor)\s*\.?\s*\d+[\s-]*(?:days?|weeks?|wks?|d)\b", re.I)  # "x 3 days", "1x3 days", "0x. 5 days"
INSTR = re.compile(r"\b(after food|before food|before breakfast|after meals?|empty stomach|at night|with water)\b", re.I)
ADVICE = re.compile(r"\b(rest|fluids?|water|diet|avoid|review|gargles?|steam|follow up|light food|ors after)\b", re.I)
PREFIX_FORM = {"tab": "tablet", "tabs": "tablet", "taba": "tablet", "caps": "capsule", "syp": "syrup", "susp": "syrup", "inj": "injection",
               "oint": "ointment", "drop": "drops"}


def _dose(line: str) -> dict:
    s, f = SCHED.search(line), FREQ.search(line)
    d, i = DUR.search(line), INSTR.search(line)
    return {"frequency": (s or f).group(0).replace(" ", "") if (s or f) else "",
            "duration": d.group(0) if d else "", "instructions": i.group(0) if i else ""}


def _stem(name: str) -> str:
    k = norm(name)
    return k.split()[0] if k else ""


def parse(text: str) -> list[dict]:
    ix = index()
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    mark = next((i for i, l in enumerate(lines) if RX_MARK.match(l)), None)
    body = lines if mark is None else [RX_MARK.sub("", lines[mark])] + lines[mark + 1:]
    need = 88 if mark is not None else 92  # no Rx marker: letterhead lines are in play, so demand a stronger match
    items: list[dict] = []
    for line in filter(None, body):
        unclear = "[" in line
        clean = NUM.sub("", line.replace("[", "").replace("]", "")).strip()
        m = FORM_PREFIX.match(clean)
        if m and m.end() < len(clean) and clean[m.end()].isalpha() and not clean[m.end()].isupper():
            m = None  # "Capoten" is a brand, not "Cap. oten"; "SypAscoril" still splits
        rest = clean[m.end():].lstrip(" .,:") if m else BULLET.sub("", clean)
        cut = min([x.start() for x in (SCHED.search(rest), FREQ.search(rest), DUR.search(rest), INSTR.search(rest)) if x] + [len(rest)])
        name = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", rest[:cut]).strip(" -,:;")  # "Ondem4" -> "Ondem 4"
        form = FORMS.get(PREFIX_FORM.get(m.group(1).lower(), m.group(1).lower())) if m else form_of(rest[:cut])  # "ORS sachet"
        wordy = re.search(r"[A-Za-z]{3}", name)
        cands = ix.candidates(name, 4, form) if wordy else []
        top = cands[0] if cands else None
        dose = _dose(clean)
        if not m and ADVICE.search(rest):
            top = None  # "Review if fever > 3 days" is advice even if a brand sounds similar
        if not ((m or form) and wordy or (top and top["score"] >= need)):
            last = items[-1] if items else None
            if last and last["category"] == "buy" and any(dose.values()) and not last["frequency"]:
                last.update({k: v for k, v in dose.items() if v})  # dose written on the line under the name
            elif ADVICE.search(rest) or line.startswith(("-", "•", "*")):
                items.append({"category": "advice", "line": rest.lstrip("-•* "), "name_as_read": "", "needs_check": False,
                              "reasons": [], "candidates": []})
            continue
        reasons, pick = [], None
        if not top or top["score"] < 70:
            reasons.append("no_confident_match")
        else:
            pick = top
            if top["score"] < 85:
                reasons.append("weak_match")
            if len(cands) > 1 and cands[1]["score"] >= top["score"] - 3 and _stem(cands[1]["name"]) != _stem(top["name"]):
                reasons.append("similar_names")
        if unclear:
            reasons.append("unclear_letters")
        items.append({"category": "buy", "line": clean, "name_as_read": name or clean, "form": form, **dose,
                      "matched_brand": pick["name"] if pick else None, "composition": pick["composition"] if pick else None,
                      "schedule": ix.schedule(pick["composition"]) if pick else None,
                      "candidates": [c["name"] for c in cands if c["score"] >= 70],  # below 70 the chips are noise
                      "reasons": reasons, "needs_check": bool(reasons)})
    return items


def _read(path: Path) -> dict:
    ocr = extract_text(Path(path))
    return {"items": parse(ocr["text"]), "method": ocr["method"], "confidence": ocr["confidence"], "notes": ocr["notes"]}


async def read_prescription(path: str | Path) -> dict:
    return await asyncio.to_thread(_read, Path(path))  # docTR and Gemini calls block


if __name__ == "__main__":  # self-check: python -m backend.rx.pipeline   |  full chain on a file: ... <file>
    import sys
    if len(sys.argv) > 1:
        print(json.dumps(_read(Path(sys.argv[1])), indent=1, ensure_ascii=False))
        sys.exit()
    got = parse("Dr. Specimen Sample, MBBS\nC/o: Fever x 2 days\nRx\n1. Tab. Dolo 650\n1-0-1 x 3 days, after food\n"
                "2. Tab. [Azithral] 500\n- Plenty of fluids, rest\n~Sample~")
    buy = [i for i in got if i["category"] == "buy"]
    assert [i["matched_brand"] for i in buy] == ["Dolo 650 Tablet", "Azithral 500 Tablet"], buy
    assert buy[0]["frequency"] == "1-0-1" and buy[0]["duration"] == "x 3 days" and buy[0]["instructions"] == "after food"
    assert buy[1]["needs_check"] and "unclear_letters" in buy[1]["reasons"] and not buy[0]["needs_check"], buy
    assert [i["line"] for i in got if i["category"] == "advice"] == ["Plenty of fluids, rest"], got
    # docTR's real output on samples/specimen_2_cold.jpg (OCR quirks: "Aeithral", "SypAscoril", "Rolo650", "L" bullets)
    got = parse("Dr. Specimen Sample, MBBS\nC/o: : Cold; cough, sore throot\nRx\n1. Tab, Aeithral 500\n1-0-0X3-days\n"
                "2. Tab. Montair LC:\nD-0-1 X 5days\n3.SypAscoril LS\n2sp TRSX5 days\n4.Tab, Rolo650\nSOS for fever\n"
                "L Steam inhalation BR\nL Warm salt water gargles\nNSamplen\nSPECIMENFORSOFTWARETESTING NOTAREALPRESCRIPTION")
    buy = [i for i in got if i["category"] == "buy"]
    assert [i["matched_brand"] for i in buy][:3] == ["Azithral 500 Tablet", "Montair-LC Tablet", "Ascoril LS Syrup"], buy
    assert len(buy) == 4 and buy[3]["needs_check"], buy  # "Rolo650" must be flagged, never silently swapped
    assert buy[0]["frequency"] == "1-0-0" and buy[0]["duration"] and buy[3]["frequency"] == "SOS", buy
    assert len([i for i in got if i["category"] == "advice"]) == 2, got
    print("rx parser ok")
