"""Make made-up specimen prescriptions for testing the reader. No real patient, doctor or clinic.

python -m backend.rx.samples.make_samples   ->  backend/rx/samples/specimen_*.jpg + truth.json
Uses fonts that ship with Windows (Ink Free, Segoe Print/Script); falls back to PIL's default elsewhere.
"""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent
FONTS = Path("C:/Windows/Fonts")

# (file, handwriting font, messiness 0-2, lines). Brand lines: (as written, true brand in the drug list).
SAMPLES = [
    ("specimen_1_fever.jpg", "segoepr.ttf", 0, "Fever, body ache x 2 days", [
        ("Tab. Dolo 650", "Dolo 650 Tablet", "1-0-1 x 3 days, after food"),
        ("Tab. Pan 40", "Pan 40 Tablet", "1-0-0 x 5 days, before breakfast"),
        ("ORS sachet", None, "1 in 1 L water, sip through the day"),
    ], ["Plenty of fluids, rest", "Review if fever > 3 days"]),
    ("specimen_2_cold.jpg", "Inkfree.ttf", 1, "Cold, cough, sore throat", [
        ("Tab. Azithral 500", "Azithral 500 Tablet", "1-0-0 x 3 days"),
        ("Tab. Montair LC", "Montair-LC Tablet", "0-0-1 x 5 days"),
        ("Syp. Ascoril LS", "Ascoril LS Syrup", "2 tsp TDS x 5 days"),
        ("Tab. Dolo 650", "Dolo 650 Tablet", "SOS for fever"),
    ], ["Steam inhalation BD", "Warm salt water gargles"]),
    ("specimen_3_stomach.jpg", "segoesc.ttf", 2, "Loose motions, stomach pain", [
        ("Tab. O2", "O2 Tablet", "1-0-1 x 5 days"),
        ("Cap. Econorm", "Econorm Capsule", "1-0-1 x 3 days"),
        ("Tab. Meftal Spas", "Meftal-Spas Tablet", "SOS for cramps"),
        ("Tab. Ondem 4", "Ondem 4 Tablet", "SOS for vomiting"),
    ], ["Light food: khichdi, curd rice", "ORS after every loose stool"]),
]


def font(name, size):
    try:
        return ImageFont.truetype(str(FONTS / name), size)
    except OSError:
        return ImageFont.load_default(size)


def make(fname, hand, mess, complaint, meds, advice, rng):
    W, H = 1240, 1754
    img = Image.new("RGB", (W, H), (252, 250, 244))
    d = ImageDraw.Draw(img)
    head, small, hw = font("arialbd.ttf", 44), font("arial.ttf", 26), font(hand, 46 - 2 * mess)
    d.rectangle([0, 0, W, 190], fill=(232, 240, 250))
    d.text((60, 40), "Dr. Specimen Sample, MBBS", font=head, fill=(20, 50, 110))
    d.text((60, 105), "Demo Health Centre  ·  NOT A REAL CLINIC  ·  Reg. No. 00000", font=small, fill=(60, 80, 120))
    d.line([60, 250, W - 60, 250], fill=(180, 180, 180), width=2)
    d.text((60, 210), "Name: Test Student     Age/Sex: 20/M     Date: __/__/____", font=small, fill=(40, 40, 40))
    y = 290
    d.text((60, y), f"C/o: {complaint}", font=hw, fill=(25, 30, 90)); y += 110
    d.text((60, y), "Rx", font=font("arialbd.ttf", 64), fill=(25, 30, 90)); y += 100
    for k, (written, _, dose) in enumerate(meds, 1):
        x = 100 + rng.randint(-8, 8) * mess
        d.text((x, y), f"{k}. {written}", font=hw, fill=(25, 30, 90))
        d.text((x + 60, y + 62), dose, font=font(hand, 36 - 2 * mess), fill=(25, 30, 90))
        y += 150 + rng.randint(-10, 10) * mess
    y += 30
    for a in advice:
        d.text((100, y), f"- {a}", font=font(hand, 38), fill=(25, 30, 90)); y += 64
    d.text((W - 420, H - 230), "~Sample~", font=font(hand, 56), fill=(25, 30, 90))
    d.text((60, H - 80), "SPECIMEN FOR SOFTWARE TESTING · NOT A REAL PRESCRIPTION", font=small, fill=(170, 30, 30))
    if mess:  # a phone photo: slight tilt and blur
        img = img.rotate(rng.uniform(-2.5, 2.5) * mess, expand=False, fillcolor=(235, 232, 225), resample=Image.BICUBIC)
        img = img.filter(ImageFilter.GaussianBlur(0.6 * mess))
    img.save(OUT / fname, quality=88)
    return {"complaint": complaint, "items": [{"written": w, "brand": b, "dose": s} for w, b, s in meds], "advice": advice}


if __name__ == "__main__":
    rng = random.Random(7)
    truth = {f: make(f, h, m, c, meds, adv, rng) for f, h, m, c, meds, adv in SAMPLES}
    (OUT / "truth.json").write_text(json.dumps(truth, indent=1))
    from ..drugs import index  # every true brand must exist in the drug list, or the sample is useless
    missing = [i["brand"] for t in truth.values() for i in t["items"] if i["brand"] and not index().lookup(i["brand"])]
    assert not missing, f"not in drug list: {missing}"
    print("wrote", ", ".join(truth))
