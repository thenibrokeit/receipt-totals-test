"""Mark saved answers against the real ones.

usage: score.py DATA_DIR RUN.json [RUN.json ...]      marks answers from ask.py or `table.py ask`
       score.py DATA_DIR --table TABLE.json           marks the extracted table against the real receipts
Exit code 0 means it could mark everything; the marks themselves are in the output.
"""
import json, re, sys
from pathlib import Path

# Words that tell the reader the answer may not cover every receipt.
WARNS = re.compile(r"only|provided|retrieved|shown|given|these (\w+ )?receipts|may not|might not|not all|incomplete|"
                   r"don't know|do not know|cannot|can't|based on", re.I)


def num(x):
    m = re.search(r"-?\d[\d,]*\.?\d*", str(x))
    return round(float(m.group(0).replace(",", "")), 2) if m else None


def right(q, got):
    if got is None:
        return False
    if q["type"] in ("money", "count"):
        return num(got) == round(float(q["answer"]), 2)
    return str(q["answer"]).lower() in str(got).lower()


def table(data, path):
    """Files whose row is not an exact copy of the real receipt."""
    real = {r["id"]: r for r in json.load(open(data / "truth.json"))}
    rows = json.load(open(path))["rows"]
    bad = []
    for f, t in real.items():
        r = rows.get(f) or {}
        same = (r.get("number") == t["number"] and str(r.get("store", "")).lower() == t["store"].lower()
                and r.get("date") == t["date"] and num(r.get("total")) == t["total"]
                and [[i.get("name"), num(i.get("price"))] for i in r.get("items") or []] == t["items"])
        if not same:
            bad.append(f)
    return len(real), bad


if __name__ == "__main__":
    data = Path(sys.argv[1])
    if sys.argv[2] == "--table":
        n, bad = table(data, sys.argv[3])
        print(f"## table {sys.argv[3]}: {n - len(bad)} of {n} receipts copied exactly; wrong: {bad}")
        sys.exit(0)
    qs = json.load(open(data / "questions.json"))
    for path in sys.argv[3 - 1:]:
        run = json.load(open(path))
        tag = f"top {run['top']}" if run["method"] == "retrieve" else "table"
        print(f"## {run['model']} {tag} {path}")
        score = {"one": [0, 0], "many": [0, 0]}
        quiet_wrong = 0
        for q in qs:
            if q["id"] not in run["results"]:
                continue
            r = run["results"][q["id"]]
            ok = right(q, r["answer"])
            score[q["kind"]][0] += ok
            score[q["kind"]][1] += 1
            note = ""
            if run["method"] == "retrieve":
                seen = len(set(r["retrieved"]) & set(q["needs"]))
                warned = bool(WARNS.search(r["raw"].split("ANSWER:")[0]))
                quiet_wrong += (not ok) and not warned
                note = f"saw {seen} of {len(q['needs'])} needed; {'warned' if warned else 'no warning'}"
            elif r.get("error"):
                note = "query failed: " + r["error"]
            print(f"  {q['id']} {q['kind']:4} {'right' if ok else 'WRONG':5} got {str(r['answer'])[:32]!r:36} want {q['answer']!r:22} {note}")
        line = f"  one receipt: {score['one'][0]}/{score['one'][1]} right; many receipts: {score['many'][0]}/{score['many'][1]} right"
        if run["method"] == "retrieve":
            line += f"; wrong with no warning: {quiet_wrong}"
        print(line)
