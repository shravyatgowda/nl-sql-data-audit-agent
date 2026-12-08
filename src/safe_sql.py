"""Read-only SQL guard. Only a single SELECT/WITH statement is allowed, and the
connection is additionally opened in read-only mode (defence in depth)."""
import re, sqlite3
from pathlib import Path

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex)\b", re.I)

def is_safe(sql: str) -> tuple[bool, str]:
    s = sql.strip().rstrip(";").strip()
    if ";" in s: return False, "multiple statements not allowed"
    if not re.match(r"^(select|with)\b", s, re.I): return False, "only SELECT/WITH allowed"
    if FORBIDDEN.search(s): return False, "forbidden keyword"
    return True, "ok"

def run_readonly(db: Path, sql: str, limit: int = 100):
    ok, why = is_safe(sql)
    if not ok: raise PermissionError(f"Blocked: {why}")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cur = con.execute(sql)
    cols = [c[0] for c in cur.description]
    return cols, cur.fetchmany(limit)
