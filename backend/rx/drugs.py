"""Indian medicine brand list + fuzzy lookup: the anchor that turns a shaky reading into a real product.

Data: junioralive/Indian-Medicine-Dataset (MIT, ~254k allopathy brands with composition).
The CSV is downloaded once into backend/rx/data/ (gitignored).
"""
import json
import math
import re
import urllib.request
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

DATA = Path(__file__).with_name("data")
CSV = DATA / "indian_medicine_data.csv"
URL = "https://raw.githubusercontent.com/junioralive/Indian-Medicine-Dataset/main/DATA/updated_indian_medicine_data.csv"

FORMS = {
    "tablet": "tablet", "tab": "tablet", "capsule": "capsule", "cap": "capsule", "syrup": "syrup", "syp": "syrup",
    "suspension": "syrup", "susp": "syrup", "liquid": "syrup", "solution": "solution", "ointment": "ointment",
    "oint": "ointment", "cream": "cream", "gel": "gel", "lotion": "lotion", "drop": "drops", "drops": "drops",
    "injection": "injection", "inj": "injection", "sachet": "powder", "powder": "powder", "granules": "powder",
    "spray": "spray", "inhaler": "inhaler", "respules": "inhaler", "rotacap": "inhaler", "soap": "soap", "shampoo": "shampoo",
}
# Words that describe the pack, not the brand.
NOISE = set(FORMS) | {"oral", "dusting", "skin", "eye", "ear", "nasal", "mg", "ml", "gm", "g", "mcg", "iu", "w/w", "w/v", "kid", "kids"}
# Ingredients that are fine without a prescription; anything else is treated as Rx (pharmacist approves).
OTC = {"paracetamol", "cetirizine", "levocetirizine", "fexofenadine", "oral rehydration salts", "sodium chloride", "potassium chloride",
       "dextrose", "zinc", "calcium", "vitamin", "multivitamin", "lactobacillus", "saccharomyces", "bacillus clausii",
       "simethicone", "magnesium hydroxide", "aluminium hydroxide", "xylometazoline", "oxymetazoline", "menthol",
       "povidone iodine", "neomycin", "bacitracin", "polymyxin", "clotrimazole", "ascorbic acid", "folic acid", "methylcobalamin"}


def norm(s: str) -> str:
    """'Augmentin 625 Duo Tablet' -> 'augmentin 625 duo'; '500mg' -> '500'."""
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(mg|ml|gm|g|mcg|iu|%)\b", r"\1", s.lower())
    s = re.sub(r"[^a-z0-9.%]+", " ", s)
    return " ".join(w for w in s.split() if w not in NOISE)


def form_of(name: str) -> str | None:
    for w in reversed(re.findall(r"[a-z]+", name.lower())):
        if w in FORMS:
            return FORMS[w]
    return None


class DrugIndex:
    def __init__(self, csv: Path = CSV):
        if not csv.exists():
            DATA.mkdir(exist_ok=True)
            urllib.request.urlretrieve(URL, csv)
        d = pd.read_csv(csv, usecols=["name", "Is_discontinued", "manufacturer_name", "short_composition1", "short_composition2",
                                      "price", "pack_size_label", "medicine_desc", "side_effects", "drug_interactions"])
        d = d[~d["Is_discontinued"].astype(bool)].fillna("")
        self.rows = []
        self.info: dict[int, tuple] = {}  # leaflet text exists for ~3% of rows (the popular brands)
        self.by_stem: dict[str, list[int]] = defaultdict(list)
        self.by_name: dict[str, int] = {}
        for name, maker, c1, c2, price, pack, desc, se, ix in zip(
                d["name"], d["manufacturer_name"], d["short_composition1"], d["short_composition2"],
                d["price"], d["pack_size_label"], d["medicine_desc"], d["side_effects"], d["drug_interactions"]):
            key = norm(name)
            if not key:
                continue
            comp = " + ".join(x.strip() for x in (c1, c2) if x.strip())
            i = len(self.rows)
            self.by_stem[key.split()[0]].append(i)
            self.by_name.setdefault(name.lower(), i)
            self.rows.append({"name": name, "key": key, "maker": maker, "composition": comp, "form": form_of(name),
                              "price": float(price) if price != "" else None, "pack": pack})
            if desc or se or ix:
                self.info[i] = (desc, se, ix)
        self.stems = list(self.by_stem)

    def candidates(self, text: str, k: int = 6, form: str | None = None) -> list[dict]:
        """Best brands for a reading like 'Levoflox 500' or 'Tab Levofox'. Score 0-100."""
        q = norm(text)
        if not q:
            return []
        qs = q.split()[0]
        qnums = set(re.findall(r"\d+(?:\.\d+)?", q))
        out = {}
        for stem, s_score, _ in process.extract(qs, self.stems, scorer=fuzz.ratio, limit=12, score_cutoff=55):
            n = len(self.by_stem[stem])
            for i in self.by_stem[stem]:
                r = self.rows[i]
                full = fuzz.token_sort_ratio(q, r["key"])
                score = .7 * s_score + .3 * full + min(4, math.log2(n))  # small prior for big brands with many variants
                if form and r["form"] and r["form"] != form:
                    score -= 8
                rnums = set(re.findall(r"\d+(?:\.\d+)?", r["key"]))
                if qnums and rnums:  # the written strength picks the variant
                    score += 5 if qnums & rnums else -5
                if r["key"] not in out or out[r["key"]]["raw"] < score:
                    out[r["key"]] = {**r, "raw": score}
        best = sorted(out.values(), key=lambda r: -r["raw"])[:k]
        return [{**r, "score": round(min(r.pop("raw"), 100), 1)} for r in best]

    @staticmethod
    def schedule(composition: str) -> str:
        parts = [p.split("(")[0].strip().lower() for p in composition.split("+") if p.strip()]
        return "OTC" if parts and all(any(o in p for o in OTC) for p in parts) else "Rx"

    def search(self, text: str, k: int = 8) -> list[dict]:
        """Type-ahead for adding a medicine by hand: brands starting with what's typed, then typo-tolerant matches."""
        q = norm(text)
        if len(q) < 2:
            return []
        qs = q.split()[0]
        stems = sorted((s for s in self.stems if s.startswith(qs)), key=lambda s: -len(self.by_stem[s]))[:6]
        if not stems:
            return [self.card(self.by_name[c["name"].lower()], full=False) for c in self.candidates(text, k)]
        qt = q.split()
        typed = lambda key: sum(any(w.startswith(t) for w in key.split()) for t in qt) / len(qt)  # 'dolo 6' -> Dolo 650, not Dolo Drops
        # prefix match, then closeness, then what students usually buy: tablets/capsules and well-documented (popular) brands
        scored = [(40 * typed(r["key"]) + fuzz.ratio(q, r["key"]) + min(4, math.log2(len(self.by_stem[s])))
                   + (8 if i in self.info else 0) + (8 if r["form"] in ("tablet", "capsule") else 0), i)
                  for s in stems for i in self.by_stem[s] for r in [self.rows[i]]]
        out, seen = [], set()
        for _, i in sorted(scored, reverse=True):
            if self.rows[i]["name"].lower() not in seen:  # same name from two makers/packs: show it once
                seen.add(self.rows[i]["name"].lower()); out.append(self.card(i, full=False))
            if len(out) == k:
                break
        return out

    def card(self, i: int, full: bool = True) -> dict:
        """What the app shows about one medicine. Leaflet facts come straight from the dataset, never generated."""
        r = self.rows[i]
        out = {"name": r["name"], "composition": r["composition"], "maker": r["maker"], "price": r["price"],
               "pack": r["pack"], "form": r["form"], "schedule": self.schedule(r["composition"]), "hasInfo": i in self.info}
        if full and i in self.info:
            desc, se, ix = self.info[i]
            out["about"] = " ".join(re.split(r"(?<=\.)\s*(?=[A-Z])", desc)[:2]).strip()  # first two sentences
            out["sideEffects"] = [s.strip() for s in se.split(",") if s.strip()][:6]
            try:
                j = json.loads(ix) if ix else {}
                out["interactsWith"] = [{"drug": dr, "effect": ef} for dr, ef in zip(j.get("drug", []), j.get("effect", []))]
            except ValueError:
                out["interactsWith"] = []
        return out

    def lookup(self, name: str) -> dict | None:
        i = self.by_name.get(name.lower())
        if i is None:
            c = self.candidates(name, 1)
            i = self.by_name.get(c[0]["name"].lower()) if c and c[0]["score"] >= 90 else None
        return None if i is None else self.card(i)

    def interactions(self, cards: list[dict]) -> list[dict]:
        """Pairs on this list where one medicine's leaflet names an ingredient of another. Flagged for the pharmacist only."""
        out = []
        for a in cards:
            for x in a.get("interactsWith", []):
                for b in cards:
                    if b is not a and x["drug"].lower() in b["composition"].lower():
                        out.append({"a": a["name"], "b": b["name"], "drug": x["drug"], "effect": x["effect"]})
        return out


@lru_cache(maxsize=1)
def index() -> DrugIndex:
    return DrugIndex()


if __name__ == "__main__":  # self-check: python -m backend.rx.drugs
    ix = index()
    assert ix.search("dolo 6")[0]["name"].startswith("Dolo 650"), ix.search("dolo 6")[:2]
    assert ix.search("azitral")  # typo still finds Azithral via the fuzzy fallback
    dolo = ix.lookup("Dolo 650 Tablet")
    assert dolo["schedule"] == "OTC" and dolo["about"] and dolo["sideEffects"], dolo
    nim = next(r for r in ix.search("nimulid") if "Nimesulide" in r["composition"])
    hits = ix.interactions([dolo, ix.lookup(nim["name"])])
    assert any(h["drug"] == "Nimesulide" for h in hits), hits
    print("drug index ok:", len(ix.rows), "brands,", len(ix.info), "with leaflet info")
