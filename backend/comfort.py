"""Comfort-food tagging for Mom Mode: score Swiggy menu items per symptom from their name and description.

Rules we own and can tune (no model needed). Wording rule from the brief: "comfort food", never "healing food".
"""
import re

# Searches whose results feed the rails. The same names are the "Mummy ka menu" circles, so one cached call serves both.
QUERIES = ["Khichdi", "Soup", "Curd Rice", "Idli", "Dal Rice", "Rasam", "Ginger Tea"]

# Words that make a dish heavy, oily or spicy: bad for every symptom.
HEAVY = {"fried": 4, "deep fried": 4, "fry": 2, "spicy": 3, "chilli": 3, "chili": 3, "schezwan": 4, "szechuan": 4,
         "manchurian": 3, "tandoori": 2, "butter": 1, "cheese": 3, "pizza": 4, "burger": 4, "biryani": 3, "kebab": 3,
         "pakoda": 4, "pakora": 4, "samosa": 4, "fries": 4, "masala": 1, "peri peri": 3, "cola": 3, "crispy": 2,
         "65": 3, "lollipop": 3, "tikka": 2, "makhani": 2, "cream": 1, "mayo": 3, "loaded": 2, "chatpata": 2, "hot and sour": 2}

SYMPTOMS = {
    "fever": {"tag": "Halka & garam",
              "queries": ["Khichdi", "Soup", "Dal Rice", "Idli"],
              "good": {"khichdi": 3, "soup": 3, "dal": 2, "idli": 2, "rasam": 2, "porridge": 2, "daliya": 2, "dalia": 2,
                       "upma": 1, "plain rice": 2, "curd rice": 1, "moong": 2, "steamed": 1, "clear": 2, "toast": 1},
              "avoid": {}},
    "cold": {"tag": "Garam garam",
             "queries": ["Soup", "Rasam", "Ginger Tea", "Khichdi"],
             "good": {"soup": 3, "rasam": 3, "ginger": 2, "adrak": 2, "tulsi": 2, "pepper": 2, "haldi": 2, "turmeric": 2,
                      "kadha": 3, "tea": 1, "chai": 1, "khichdi": 2, "hot": 1},
             "avoid": {"curd": 3, "dahi": 3, "raita": 3, "lassi": 3, "cold": 3, "ice": 3, "chilled": 3, "shake": 3, "juice": 2}},
    "stomach": {"tag": "Pet-friendly",
                "queries": ["Curd Rice", "Khichdi", "Idli", "Dal Rice"],
                "good": {"curd rice": 3, "curd": 2, "dahi": 2, "khichdi": 3, "idli": 2, "plain": 2, "banana": 2,
                         "buttermilk": 2, "chaas": 2, "moong": 2, "boiled": 1, "toast": 1, "dal rice": 2},
                "avoid": {"chole": 3, "rajma": 3, "egg": 2, "chicken": 2, "mutton": 3, "fish": 2, "shake": 2, "coffee": 2}},
    "throat": {"tag": "Soft & warm",
               "queries": ["Soup", "Khichdi", "Ginger Tea", "Dal Rice"],
               "good": {"soup": 3, "honey": 2, "ginger": 2, "adrak": 2, "khichdi": 2, "dal": 2, "porridge": 2, "warm": 1, "tea": 1},
               "avoid": {"cold": 3, "ice": 3, "chilled": 3, "chips": 3, "sour": 2, "tamarind": 2, "achar": 2, "pickle": 2, "juice": 1}},
}


def _hits(words: dict, text: str) -> float:
    return sum(w for k, w in words.items() if re.search(rf"\b{re.escape(k)}\b", text))


def score(name: str, desc: str, symptom: str, veg: bool = False, best: bool = False) -> float:
    """> 0 means a comfort pick for this symptom. The name must carry a positive word; descriptions only add or subtract."""
    s = SYMPTOMS[symptom]
    n, d = (name or "").lower(), (desc or "").lower()
    good = _hits(s["good"], n)
    if good < 2:
        return 0
    bad = _hits(HEAVY, n) + 3 * _hits(s["avoid"], n) + .5 * (_hits(HEAVY, d) + _hits(s["avoid"], d))
    return round(good + .5 * _hits(s["good"], d) - bad + (.5 if veg else 0) + (.5 if best else 0), 1)


def rails(dishes: list[dict], per_rest: int = 2, size: int = 10) -> dict:
    """dishes: UI-shaped dishes ({name, desc, veg, best, inStock, rest:{id}, query}). Returns symptom -> top picks."""
    out = {}
    for key, s in SYMPTOMS.items():
        scored, seen = [], set()
        for d in dishes:
            if d.get("query") not in s["queries"] or not d.get("inStock", True) or d["id"] in seen:
                continue
            sc = score(d["name"], d.get("desc", ""), key, d.get("veg", False), d.get("best", False))
            if sc > 0:
                seen.add(d["id"])
                scored.append({**d, "score": sc, "tag": "Maa approved" if sc >= 5 else s["tag"]})
        scored.sort(key=lambda x: -x["score"])
        picks, per = [], {}
        for d in scored:  # variety: at most `per_rest` dishes from one restaurant
            rid = d["rest"]["id"]
            if per.get(rid, 0) < per_rest:
                per[rid] = per.get(rid, 0) + 1
                picks.append(d)
        out[key] = picks[:size]
    return out


if __name__ == "__main__":  # quick self-check: python -m backend.comfort
    assert score("Moong Dal Khichdi", "soft, light", "fever", veg=True) > 3
    assert score("Chilli Paneer Khichdi Fried", "", "fever") <= 0
    assert score("Chicken Biryani", "with dal", "fever") == 0           # positive word only in the description
    assert score("Curd Rice", "", "stomach") > 0 and score("Curd Rice", "", "cold") <= 0
    assert score("Tomato Soup", "", "throat") > 0 and score("Cold Coffee", "", "throat") == 0
    print("comfort scorer ok")
