"""Card-id resolution — delegates to store's single-pass map (no rescan)."""
from . import store as _s
FIELDS = ["card1","card2","card3","card4","card5","card6"]
def card_id_for(customer_id: str, row: dict) -> str:
    _s.load_all()
    fp = tuple(row.get(c, "") for c in FIELDS)
    return _s._cardmap.get(customer_id, {}).get(fp, f"{customer_id}-K1")
