# I asked AI how much I spent. It read 4 of my 40 receipts.

Test script from the Then I Broke It video about adding up receipts with "chat with your documents".

It writes 40 invented text receipts (8 stores, 3 months, real total 1040.52) and 12 questions. Six questions need one receipt. Six need many: totals, counts, the biggest one. Then it asks the same questions three ways and marks every answer against the real one.

You need Python 3, [Ollama](https://ollama.com) with the `bge-m3` embedding model, and [Claude Code](https://claude.com/claude-code) signed in (the scripts call the `claude` command). The receipts are sent to Anthropic and count toward your usage. If your `claude` version uses other model names, change them in `make_runs.sh`.

## Run it

```bash
ollama pull bge-m3
zsh make_runs.sh        # every 40-receipt run from the video; needs zsh
cat runs/scores.txt
```

Or one step at a time:

```bash
python3 demo/make_receipts.py data

# the usual setup: search returns the closest 4 receipts, the model answers from those
python3 demo/ask.py data top4.json --model claude-haiku-5-5 --top 4
python3 demo/score.py data top4.json

# no search: paste every receipt in
python3 demo/ask.py data all.json --model claude-haiku-5-5 --all
python3 demo/score.py data all.json

# copy every receipt into a table once, then the model only writes SQL
python3 demo/table.py extract data table.json --model claude-haiku-5-5
python3 demo/score.py data --table table.json
python3 demo/table.py ask data table.json sql.json --model claude-haiku-5-5
python3 demo/score.py data sql.json
```

`make_runs.sh` only covers 40 receipts. For more, make a bigger pile and run the steps by hand:

```bash
python3 demo/make_receipts.py data200 5      # 200 receipts
python3 demo/make_receipts.py data1000 25    # 1000 receipts
python3 demo/ask.py data1000 all1000.json --model claude-sonnet-5-6 --all --only many
```

`table.py extract` makes one model call per receipt, so 1000 receipts is 1000 calls. Check your usage first.

## What I got

The six adding questions, right out of 6, December 2026:

| Setup | Claude Sonnet 5.6 | Claude Haiku 5.5 |
|---|---|---|
| Search returns 4 of 40 | 0, 0 | 0, 0 |
| Search returns 10 of 40 | 2 | 2 |
| Search returns 20 of 40 | 2 | 2 |
| Search returns all 40 of 40 | 6 | 6 |
| Paste all 200 in | 6, 6 | 6, 6 |
| Paste all 1000 in | 6, 6 | 4, 3 |
| Table of 40, model writes SQL | 6, 6 | 6, 6 |
| Table of 1000, model writes SQL | not run | 6, 6 |

Two numbers mean two runs. The 200 and 1000 rows ran only the six adding questions. The six one-receipt questions were right in every search run.

With 4 receipts returned, the grand total came back as 133.90. The real one is 1040.52. The sum was correct for the four receipts the model was shown. In 24 wrong answers, 12 said something like "across the four receipts", and 3 said that other receipts were not counted.

Copying receipts into the table: all 40 rows exact, and all 1000 rows exact. With the 40-receipt table, Haiku missed one of the six one-receipt questions in both runs: its query added tax to a subtotal question. Sonnet got all 12.

## Limits

- The receipts are tidy plain text. I haven't tested scans, PDFs or photos. For photos, see the [blurry receipt test](https://github.com/thenibrokeit/blurry-receipt-test).
- One search setup only: one receipt per chunk, `bge-m3`, closest 4 (then 10, 20, 40). No reranking, no keyword search, no agent that searches again.
- Most groups ran once or twice, so expect small differences.
- The "12 said" and "3 said" counts came from reading each wrong answer. `score.py` also counts warning words with a pattern, and that count is looser, so the two won't match.

Every store, item and price is made up.
