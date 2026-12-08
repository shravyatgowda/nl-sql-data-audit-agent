#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python src/generate_data.py
python src/audit.py > /dev/null
rm -f output/query_log.jsonl
while IFS= read -r q; do python src/agent.py "$q" > /dev/null; done < examples/questions.txt
python -m pytest -q
