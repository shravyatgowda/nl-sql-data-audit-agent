"""Automated data-integrity audit: null rates, broken foreign keys, duplicate
keys, and out-of-range values. Writes output/audit_report.json + audit_log.md"""
import json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "retail.db"
NULL_THRESHOLD = 0.01   # flag columns with >1% nulls

def null_rates(con):
    out = []
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for _, col, *_ in con.execute(f"PRAGMA table_info({t})").fetchall():
            k = con.execute(f"SELECT COUNT(*) FROM {t} WHERE {col} IS NULL").fetchone()[0]
            if n and k / n > NULL_THRESHOLD:
                out.append({"table": t, "column": col, "nulls": k, "rows": n, "null_pct": round(100 * k / n, 2)})
    return out

def broken_fks(con):
    out = []
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        for fk in con.execute(f"PRAGMA foreign_key_list({t})").fetchall():
            ref_t, col, ref_col = fk[2], fk[3], fk[4]
            sql = (f"SELECT COUNT(*) FROM {t} c LEFT JOIN {ref_t} p ON c.{col}=p.{ref_col} "
                   f"WHERE c.{col} IS NOT NULL AND p.{ref_col} IS NULL")
            k = con.execute(sql).fetchone()[0]
            if k:
                ex = con.execute(f"SELECT DISTINCT c.{col} FROM {t} c LEFT JOIN {ref_t} p ON c.{col}=p.{ref_col} "
                                 f"WHERE c.{col} IS NOT NULL AND p.{ref_col} IS NULL LIMIT 5").fetchall()
                out.append({"table": t, "column": col, "references": f"{ref_t}.{ref_col}",
                            "orphan_rows": k, "sample_missing_keys": [e[0] for e in ex]})
    return out

def duplicate_keys(con):
    out = []
    k = con.execute("SELECT COUNT(*) FROM (SELECT order_id FROM orders GROUP BY order_id HAVING COUNT(*)>1)").fetchone()[0]
    if k: out.append({"table": "orders", "key": "order_id", "duplicated_keys": k})
    return out

def range_checks(con):
    checks = {"orders.amount < 0": "SELECT COUNT(*) FROM orders WHERE amount < 0",
              "orders.quantity <= 0": "SELECT COUNT(*) FROM orders WHERE quantity <= 0",
              "products.unit_price <= 0": "SELECT COUNT(*) FROM products WHERE unit_price <= 0"}
    return [{"rule": r, "violations": con.execute(q).fetchone()[0]}
            for r, q in checks.items() if con.execute(q).fetchone()[0]]

def run():
    con = sqlite3.connect(DB)
    rep = {"null_spikes": null_rates(con), "broken_foreign_keys": broken_fks(con),
           "duplicate_keys": duplicate_keys(con), "range_violations": range_checks(con)}
    (ROOT / "output").mkdir(exist_ok=True)
    json.dump(rep, open(ROOT / "output" / "audit_report.json", "w"), indent=2)
    lines = ["# Data integrity audit log\n"]
    for r in rep["null_spikes"]:
        lines.append(f"- NULL SPIKE: `{r['table']}.{r['column']}` has {r['null_pct']}% nulls ({r['nulls']}/{r['rows']})")
    for r in rep["broken_foreign_keys"]:
        lines.append(f"- BROKEN FK: `{r['table']}.{r['column']}` -> {r['references']}: {r['orphan_rows']} orphan rows "
                     f"(e.g. keys {r['sample_missing_keys']}). **Root-cause hint:** upstream load did not enforce referential integrity, "
                     "or reference table is missing late-arriving records.")
    for r in rep["duplicate_keys"]:
        lines.append(f"- DUPLICATE KEY: `{r['table']}.{r['key']}` has {r['duplicated_keys']} duplicated values. "
                     "**Root-cause hint:** re-run of an ingestion batch without idempotent upsert.")
    for r in rep["range_violations"]:
        lines.append(f"- RANGE: `{r['rule']}` violated {r['violations']} times")
    (ROOT / "output" / "audit_log.md").write_text("\n".join(lines) + "\n")
    return rep

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
