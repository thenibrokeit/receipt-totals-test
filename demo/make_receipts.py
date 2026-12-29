"""Make 40 made-up text receipts, the real answers, and 12 questions.

usage: make_receipts.py OUT_DIR [TIMES]
Writes OUT_DIR/receipts/r01.txt ... r40.txt, OUT_DIR/truth.json, OUT_DIR/questions.json.
TIMES 5 makes 200 receipts over the same three months, 25 makes 1000.
Everything is invented. Same seed, same files.
"""
import datetime, json, random, sys
from pathlib import Path

STORES = {  # name: (address, visits, items per visit, catalogue)
    "Greenleaf Market": ("214 Harbour St", 9, (3, 6), {
        "Bananas": (1.2, 3.5), "Oat milk": (3.9, 5.5), "Sourdough loaf": (4.5, 6.5), "Eggs dozen": (4.0, 7.0),
        "Cheddar block": (6.0, 11.0), "Olive oil": (9.0, 18.0), "Tomatoes": (2.5, 6.0), "Rice 2kg": (5.0, 9.0),
        "Chicken thighs": (8.0, 16.0), "Spinach": (2.5, 4.5), "Yogurt tub": (3.5, 6.5), "Apples bag": (4.0, 8.0)}),
    "Brew Corner": ("9 Mill Lane", 7, (1, 3), {
        "Flat white": (4.2, 5.2), "Drip coffee": (2.8, 3.6), "Almond croissant": (4.0, 5.0),
        "Blueberry muffin": (3.5, 4.5), "Iced latte": (5.0, 6.0), "Bagel with butter": (3.0, 4.2)}),
    "Northside Pharmacy": ("77 Cedar Ave", 5, (1, 3), {
        "Toothpaste": (3.5, 6.0), "Vitamin D": (9.0, 16.0), "Bandages": (4.0, 7.5), "Shampoo": (6.0, 12.0),
        "Sunscreen": (11.0, 19.0), "Cough drops": (3.0, 5.5)}),
    "Hammer & Pine Hardware": ("1602 Quarry Rd", 4, (1, 3), {
        "Wood screws box": (5.0, 9.0), "Paint roller": (7.0, 13.0), "Duct tape": (6.0, 10.0),
        "Work gloves": (9.0, 17.0), "LED bulb 2-pack": (8.0, 14.0), "Sandpaper pack": (4.0, 8.0)}),
    "Pump 24 Fuel": ("Highway 7 at Elm", 5, (1, 2), {
        "Regular fuel": (38.0, 71.0), "Car wash": (9.0, 14.0), "Washer fluid": (5.0, 8.0)}),
    "Luna Noodle House": ("31 Lantern Row", 4, (2, 4), {
        "Beef noodle soup": (14.0, 18.0), "Pork dumplings": (9.0, 12.0), "Scallion pancake": (6.0, 8.5),
        "Jasmine tea": (3.0, 4.5), "Cold sesame noodles": (12.0, 15.0)}),
    "Paper Fox Books": ("5 Arcade Walk", 3, (1, 2), {
        "Paperback novel": (14.0, 22.0), "Notebook": (6.0, 12.0), "Greeting card": (4.0, 6.5), "Bookmark": (2.0, 4.0)}),
    "Petal & Stem Florist": ("48 Garden Gate", 3, (1, 2), {
        "Tulip bunch": (9.0, 15.0), "Potting soil": (7.0, 12.0), "Ceramic pot": (12.0, 24.0)}),
}
# One-of-a-kind items, so some questions have exactly one right receipt.
SPECIAL = {"Hammer & Pine Hardware": ("Cordless drill", 89.99), "Petal & Stem Florist": ("Orchid", 34.50),
           "Paper Fox Books": ("Road atlas", 27.95), "Northside Pharmacy": ("Digital thermometer", 18.49)}
TAX = 0.05


def build(seed=4, times=1):
    rnd = random.Random(seed)
    visits = [s for s, v in STORES.items() for _ in range(v[1] * times)]
    rnd.shuffle(visits)
    if times == 1:
        days = sorted(rnd.sample(range(87), len(visits)))  # 2026-01-02 .. 2026-03-29, one receipt a day at most
    else:
        days = sorted(rnd.choices(range(87), k=len(visits)))
    special_left, out = dict(SPECIAL), []
    for n, (store, day) in enumerate(zip(visits, days), 1):
        _, _, (lo, hi), cat = STORES[store]
        names = rnd.sample(sorted(cat), rnd.randint(lo, min(hi, len(cat))))
        items = [[name, round(rnd.uniform(*cat[name]), 2)] for name in names]
        if store in special_left:
            items.insert(rnd.randint(0, len(items)), list(special_left.pop(store)))
        sub = round(sum(p for _, p in items), 2)
        tax = round(sub * TAX + 1e-9, 2)
        date = datetime.date(2026, 1, 2) + datetime.timedelta(days=day)
        out.append({"id": f"r{n:02d}", "number": f"R-{1000 + n * 7}", "store": store, "date": date.isoformat(),
                    "time": f"{rnd.randint(8, 20):02d}:{rnd.randint(0, 59):02d}", "items": items,
                    "subtotal": sub, "tax": tax, "total": round(sub + tax, 2)})
    return out


def text(r):
    lines = [r["store"].upper(), STORES[r["store"]][0], f"Receipt #{r['number']}", f"{r['date']}  {r['time']}", ""]
    lines += [f"{name:<24}{price:>8.2f}" for name, price in r["items"]]
    lines += ["", f"{'SUBTOTAL':<24}{r['subtotal']:>8.2f}", f"{'TAX 5%':<24}{r['tax']:>8.2f}",
              f"{'TOTAL':<24}{r['total']:>8.2f}", "", "Thank you!"]
    return "\n".join(lines) + "\n"


def questions(rs):
    def find(item):
        return next((r, p) for r in rs for n, p in r["items"] if n == item)

    def money(x):
        return round(x, 2)

    drill, drill_price = find("Cordless drill")
    orchid, orchid_price = find("Orchid")
    atlas, _ = find("Road atlas")
    thermo, _ = find("Digital thermometer")
    pick = rs[17]
    by_store = {}
    for r in rs:
        by_store.setdefault(r["store"], []).append(r)
    spend = {s: money(sum(r["total"] for r in v)) for s, v in by_store.items()}
    top = max(spend, key=spend.get)
    feb = [r for r in rs if r["date"].startswith("2026-02")]
    big = max(rs, key=lambda r: r["total"])
    every = [r["id"] for r in rs]
    q = [  # (kind, question, answer type, answer, receipts you must read to know it)
        ("one", f"How much did I pay in total at {drill['store']} on {drill['date']}?", "money", drill["total"], [drill["id"]]),
        ("one", "How much did the orchid cost?", "money", orchid_price, [orchid["id"]]),
        ("one", "On what date did I buy the road atlas?", "date", atlas["date"], [atlas["id"]]),
        ("one", "Which store sold me the digital thermometer?", "name", thermo["store"], [thermo["id"]]),
        ("one", f"What was the total on receipt {pick['number']}?", "money", pick["total"], [pick["id"]]),
        ("one", "What did I pay for the cordless drill itself, before tax?", "money", drill_price, [drill["id"]]),
        ("many", "How much did I spend in total across all my receipts?", "money", money(sum(r["total"] for r in rs)), every),
        ("many", "How much did I spend at Greenleaf Market in total?", "money", spend["Greenleaf Market"],
         [r["id"] for r in by_store["Greenleaf Market"]]),
        ("many", "How many times did I go to Brew Corner?", "count", len(by_store["Brew Corner"]),
         [r["id"] for r in by_store["Brew Corner"]]),
        ("many", "How much did I spend in February 2026?", "money", money(sum(r["total"] for r in feb)), [r["id"] for r in feb]),
        ("many", "Which store did I spend the most money at overall?", "name", top, every),
        ("many", "What is the largest total on any single receipt?", "money", big["total"], every),
    ]
    return [{"id": f"q{i:02d}", "kind": k, "question": text_, "type": t, "answer": a, "needs": need}
            for i, (k, text_, t, a, need) in enumerate(q, 1)]


if __name__ == "__main__":
    out = Path(sys.argv[1])
    (out / "receipts").mkdir(parents=True, exist_ok=True)
    rs = build(times=int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    for r in rs:
        (out / "receipts" / f"{r['id']}.txt").write_text(text(r))
    (out / "truth.json").write_text(json.dumps(rs, indent=1))
    qs = questions(rs)
    (out / "questions.json").write_text(json.dumps(qs, indent=1))
    spend = {}
    for r in rs:
        spend[r["store"]] = round(spend.get(r["store"], 0) + r["total"], 2)
    print(len(rs), "receipts,", len(qs), "questions")
    print("spend by store:", sorted(spend.items(), key=lambda kv: -kv[1]))
    print("two largest receipts:", sorted((r["total"] for r in rs), reverse=True)[:2])
