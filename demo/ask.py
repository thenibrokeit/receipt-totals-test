"""The usual "chat with your documents" setup: find the closest receipts, hand them to a model, ask.

usage: ask.py DATA_DIR OUT.json --model NAME [--top 4 | --all] [--only many] [--jobs 4] [--embed bge-m3]
One receipt is one chunk. --all skips the search and hands over every receipt, in file order.
Needs Ollama for the embeddings (OLLAMA_URL, default http://127.0.0.1:11434) and the `claude` command for answers.
"""
import argparse, concurrent.futures as cf, json, math, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HOST = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")

# The wording most tutorials use for this step, plus one line so the answer can be checked by a script.
PROMPT = """You are an assistant for question-answering tasks. Use the following pieces of retrieved context to answer the question. If you don't know the answer, just say that you don't know. Use three sentences maximum and keep the answer concise.

Question: {question}

Context:
{context}

After your answer, write one last line that starts with "ANSWER: " followed by only the value: a number, a date as YYYY-MM-DD, or a name."""


def embed(model, texts):
    req = urllib.request.Request(HOST + "/api/embed", json.dumps({"model": model, "input": texts}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["embeddings"]


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def claude(model, prompt):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")}
    with tempfile.TemporaryDirectory() as empty:
        p = subprocess.run(["claude", "-p", "--model", model, "--restricted", "--strict-mcp-config", "--tools", "",
                            "--disable-slash-commands", "--no-session-persistence", "--output-format", "json"],
                           input=prompt, capture_output=True, text=True, cwd=empty, env=env, timeout=300)
    try:
        d = json.loads(p.stdout)
        if not d["is_error"]:
            return d["result"]
    except (ValueError, KeyError):
        pass
    raise RuntimeError(p.stdout[-300:] + p.stderr[-300:])


def last_answer(text):
    lines = [l.split("ANSWER:", 1)[1].strip() for l in text.splitlines() if "ANSWER:" in l]
    return lines[-1] if lines else None


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("data", type=Path); a.add_argument("out", type=Path)
    a.add_argument("--model", required=True); a.add_argument("--top", type=int, default=4)
    a.add_argument("--jobs", type=int, default=4); a.add_argument("--embed", default="bge-m3")
    a.add_argument("--all", action="store_true"); a.add_argument("--only", choices=["one", "many"])
    a = a.parse_args()
    docs = {p.stem: p.read_text() for p in sorted((a.data / "receipts").glob("r*.txt"))}
    qs = [q for q in json.load(open(a.data / "questions.json")) if a.only in (None, q["kind"])]
    ids = list(docs)
    if a.all:
        a.top, qvec = len(ids), [None] * len(qs)
    else:
        dvec = dict(zip(ids, embed(a.embed, [docs[i] for i in ids])))
        qvec = embed(a.embed, [q["question"] for q in qs])

    def one(pair):
        q, v = pair
        got = ids if a.all else sorted(ids, key=lambda i: -cosine(v, dvec[i]))[:a.top]
        prompt = PROMPT.format(question=q["question"], context="\n\n".join(docs[i] for i in got))
        t = time.time()
        raw = claude(a.model, prompt)
        return q["id"], {"retrieved": got, "raw": raw, "answer": last_answer(raw), "seconds": round(time.time() - t, 1)}

    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = dict(ex.map(one, zip(qs, qvec)))
    a.out.write_text(json.dumps({"method": "retrieve", "model": a.model, "top": a.top, "all": a.all, "embed": a.embed,
                                 "results": res}, indent=1))
    print(a.out, len(res), "answers", file=sys.stderr)
