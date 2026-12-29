"""The fix: read every receipt once into a table, then let the database do the arithmetic.

usage: table.py extract DATA_DIR TABLE.json --model NAME [--jobs 4]
       table.py ask DATA_DIR TABLE.json OUT.json --model NAME [--jobs 4]
extract: one model call per receipt, each returns one row.
ask: the model sees only the table layout and the question, and writes one SQL query. SQLite runs it.
"""
import argparse, concurrent.futures as cf, json, re, sqlite3, sys, time
from pathlib import Path

from ask import claude

EXTRACT = """Copy this receipt into JSON: {{"number": "...", "store": "...", "date": "YYYY-MM-DD", "items": [{{"name": "...", "price": 0.00}}], "subtotal": 0.00, "tax": 0.00, "total": 0.00}}
Write the store name in normal capitalisation. Reply with the JSON only.

{receipt}"""

SCHEMA = """CREATE TABLE receipts (file TEXT, number TEXT, store TEXT, date TEXT, subtotal REAL, tax REAL, total REAL);  -- one row per receipt, date is YYYY-MM-DD
CREATE TABLE items (file TEXT, name TEXT, price REAL);  -- one row per line on a receipt, price is before tax"""

ASK = """These SQLite tables hold every one of my receipts:

{schema}

Stores: {stores}

Write one SQLite query whose first column of the first row answers this question. Round money to 2 decimals.
Reply with the query only.

Question: {question}"""


def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


def load(rows):
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    for f, r in rows.items():
        db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?)",
                   (f, r.get("number"), r.get("store"), r.get("date"), r.get("subtotal"), r.get("tax"), r.get("total")))
        db.executemany("INSERT INTO items VALUES (?,?,?)", [(f, i.get("name"), i.get("price")) for i in r.get("items") or []])
    db.execute("PRAGMA query_only = ON")
    return db


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("cmd", choices=["extract", "ask"]); a.add_argument("data", type=Path); a.add_argument("table", type=Path)
    a.add_argument("out", type=Path, nargs="?"); a.add_argument("--model", required=True); a.add_argument("--jobs", type=int, default=4)
    a = a.parse_args()
    if a.cmd == "extract":
        docs = {p.stem: p.read_text() for p in sorted((a.data / "receipts").glob("r*.txt"))}
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            rows = dict(zip(docs, ex.map(lambda t: parse(claude(a.model, EXTRACT.format(receipt=t))), docs.values())))
        bad = [f for f, r in rows.items() if not isinstance(r, dict)]
        a.table.write_text(json.dumps({"model": a.model, "rows": rows}, indent=1))
        print(a.table, len(rows), "rows,", len(bad), "unreadable", bad, file=sys.stderr)
        sys.exit(1 if bad else 0)
    rows = json.load(open(a.table))["rows"]
    stores = ", ".join(sorted({r["store"] for r in rows.values()}))

    def one(q):
        t = time.time()
        raw = claude(a.model, ASK.format(schema=SCHEMA, stores=stores, question=q["question"]))
        sql = re.sub(r"^```\w*\n|\n```\s*$", "", raw.strip())
        try:
            row = load(rows).execute(sql).fetchone()
            answer, err = (None if row is None else str(row[0])), None
        except sqlite3.Error as e:
            answer, err = None, str(e)
        return q["id"], {"sql": sql, "answer": answer, "error": err, "raw": raw, "seconds": round(time.time() - t, 1)}

    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = dict(ex.map(one, json.load(open(a.data / "questions.json"))))
    a.out.write_text(json.dumps({"method": "table", "model": a.model, "table": str(a.table), "results": res}, indent=1))
    print(a.out, len(res), "answers", file=sys.stderr)
