#!/bin/zsh
# make_runs.sh   every run the film's numbers come from. Writes runs/*.json and runs/scores.txt.
# Needs: Ollama with bge-m3 reachable at $OLLAMA_URL (default 127.0.0.1:11434), and the `claude` command.
cd ${0:A:h} && mkdir -p runs
python3 demo/make_receipts.py data > runs/make.txt || exit 3
fail=0
for m in haiku:claude-haiku-5-5 sonnet:claude-sonnet-5-6; do
  tag=${m%%:*}; model=${m#*:}
  for run in top4-a:4 top4-b:4 top10:10 top20:20 top40:40; do
    out=runs/$tag-${run%%:*}.json
    [[ -s $out ]] || python3 demo/ask.py data $out --model $model --top ${run#*:} 2> ${out:r}.err || { echo "FAILED $out"; fail=1 }
  done
  [[ -s runs/$tag-table.json ]] || python3 demo/table.py extract data runs/$tag-table.json --model $model 2> runs/$tag-table.err || { echo "FAILED $tag table"; fail=1 }
  for run in a b; do
    out=runs/$tag-sql-$run.json
    [[ -s $out ]] || python3 demo/table.py ask data runs/$tag-table.json $out --model $model 2> ${out:r}.err || { echo "FAILED $out"; fail=1 }
  done
done
{
  python3 demo/score.py data runs/*-top*.json runs/*-sql-*.json
  for t in runs/*-table.json; do python3 demo/score.py data --table $t; done
} > runs/scores.txt || fail=1
cat runs/scores.txt
exit $fail
