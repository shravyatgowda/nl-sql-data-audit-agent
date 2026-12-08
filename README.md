# Natural-Language SQL & Data Integrity Audit Agent

Scans a relational database for data-quality defects (null spikes, broken foreign
keys, duplicate keys, out-of-range values), writes root-cause hints, and lets
non-technical users ask plain-English questions that become **validated read-only SQL**.

> All data is **synthetic** (fictional retail DB). Defects are injected on purpose.

## What it does
| Component | File | Notes |
|---|---|---|
| Synthetic DB with injected defects | `src/generate_data.py` | 500 customers, 60 products, 5,000 orders |
| Integrity audit | `src/audit.py` | Null rates, FK orphans, duplicate keys, range rules |
| Read-only SQL guard | `src/safe_sql.py` | Single SELECT/WITH only + read-only connection |
| NL to SQL agent | `src/agent.py` | Offline rule-based mode by default; `--llm` uses the Anthropic API if a key is set |

## Run it
```bash
pip install -r requirements.txt
./run_all.sh                       # generates data, audits, runs sample questions, tests
python src/agent.py "How many orders are there"
python src/agent.py --llm "Which city has the most returned orders"   # needs ANTHROPIC_API_KEY
```

## Results on the included synthetic data
| Finding | Count |
|---|---|
| `customers.email` null rate | 16.0% (80/500) |
| `orders.amount` null rate | 1.2% (60/5,000) |
| Orders with unknown `customer_id` | 90 |
| Orders with unknown `product_id` | 35 |
| Duplicated `order_id` values | 25 |
| Negative `amount` values | 20 |

See `output/audit_report.json`, `output/audit_log.md` (with root-cause hints) and
`output/query_log.jsonl` (every question, SQL and result).

## Safety design
- Only a single `SELECT`/`WITH` statement is accepted; keywords such as `DROP`, `UPDATE`, `ATTACH`, `PRAGMA` are rejected.
- The database is opened with `mode=ro` as a second layer of protection.
- LLM-generated SQL passes through the same guard before execution.

## Limitations (honest notes)
- The offline translator is rule-based and covers only the sample question patterns.
- LLM mode was not run in this repo's included outputs (no API key); the offline mode produced them.
- Root-cause hints are heuristics, not proof.

## License
MIT
