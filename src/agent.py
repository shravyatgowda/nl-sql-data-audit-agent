"""Plain-English -> validated read-only SQL.

Two modes:
  default : offline rule-based translator (deterministic, no API needed)
  --llm   : uses the Anthropic API if ANTHROPIC_API_KEY is set; the generated
            SQL still passes through the same read-only guard.
Every question + SQL + outcome is appended to output/query_log.jsonl.
"""
import argparse, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from safe_sql import run_readonly, is_safe

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "retail.db"
SCHEMA = """customers(customer_id, name, email, city, signup_date)
products(product_id, product_name, category, unit_price)
orders(order_id, customer_id, product_id, order_date, quantity, amount, status)"""

RULES = [
    (r"how many (customers|products|orders)", lambda m: f"SELECT COUNT(*) AS total FROM {m.group(1)}"),
    (r"orders? (with|having) (no|missing|null) (customer|customer_id)",
     "SELECT COUNT(*) AS orders_missing_customer FROM orders o LEFT JOIN customers c ON o.customer_id=c.customer_id WHERE c.customer_id IS NULL"),
    (r"(broken|orphan|invalid).*(product)",
     "SELECT COUNT(*) AS orphan_product_orders FROM orders o LEFT JOIN products p ON o.product_id=p.product_id WHERE p.product_id IS NULL"),
    (r"(broken|orphan|invalid).*(customer)",
     "SELECT COUNT(*) AS orphan_customer_orders FROM orders o LEFT JOIN customers c ON o.customer_id=c.customer_id WHERE c.customer_id IS NULL"),
    (r"(null|missing).*email", "SELECT COUNT(*) AS customers_missing_email FROM customers WHERE email IS NULL"),
    (r"(null|missing).*amount", "SELECT COUNT(*) AS orders_missing_amount FROM orders WHERE amount IS NULL"),
    (r"negative.*amount", "SELECT COUNT(*) AS negative_amount_orders FROM orders WHERE amount < 0"),
    (r"duplicate.*order", "SELECT order_id, COUNT(*) AS n FROM orders GROUP BY order_id HAVING COUNT(*)>1 ORDER BY n DESC LIMIT 20"),
    (r"revenue by (category)", "SELECT p.category, ROUND(SUM(o.amount),2) AS revenue FROM orders o JOIN products p ON o.product_id=p.product_id WHERE o.amount IS NOT NULL AND o.amount>=0 GROUP BY p.category ORDER BY revenue DESC"),
    (r"top (\d+) customers", lambda m: f"SELECT customer_id, ROUND(SUM(amount),2) AS spend FROM orders WHERE amount>=0 GROUP BY customer_id ORDER BY spend DESC LIMIT {int(m.group(1))}"),
    (r"orders per (city)", "SELECT c.city, COUNT(*) AS orders FROM orders o JOIN customers c ON o.customer_id=c.customer_id GROUP BY c.city ORDER BY orders DESC"),
]

def rule_based(q: str):
    for pat, tgt in RULES:
        m = re.search(pat, q, re.I)
        if m: return tgt(m) if callable(tgt) else tgt
    return None

def llm_sql(q: str):
    import anthropic
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6"), max_tokens=500,
        system=f"Translate the question to ONE read-only SQLite SELECT. Schema:\n{SCHEMA}\nReturn only SQL, no markdown.",
        messages=[{"role": "user", "content": q}])
    return msg.content[0].text.strip().strip("`")

def answer(q: str, use_llm=False):
    sql = llm_sql(q) if use_llm and os.environ.get("ANTHROPIC_API_KEY") else rule_based(q)
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "question": q, "sql": sql}
    if not sql:
        rec["status"] = "no_translation"
    else:
        ok, why = is_safe(sql)
        if not ok: rec["status"] = f"blocked: {why}"
        else:
            cols, rows = run_readonly(DB, sql); rec.update(status="ok", columns=cols, rows=rows[:20])
    (ROOT / "output").mkdir(exist_ok=True)
    with open(ROOT / "output" / "query_log.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")
    return rec

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("question", nargs="+"); ap.add_argument("--llm", action="store_true")
    a = ap.parse_args(); print(json.dumps(answer(" ".join(a.question), a.llm), indent=2))
