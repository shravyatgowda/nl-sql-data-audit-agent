import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from safe_sql import is_safe

def test_select_ok(): assert is_safe("SELECT * FROM orders")[0]
def test_drop_blocked(): assert not is_safe("DROP TABLE orders")[0]
def test_stacked_blocked(): assert not is_safe("SELECT 1; DELETE FROM orders")[0]
def test_update_in_select_blocked(): assert not is_safe("SELECT * FROM orders WHERE 1=1 OR update")[0]
