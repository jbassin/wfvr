"""Read TradeSkillMaster's ledger (what sold, expired, was cancelled or bought) from SavedVariables.

TSM records a sale when its mail is collected, so history starts on 2026-12-23 (install) and only
covers mail collected with TSM loaded. Stacked goods are dated when collected, single items when sold. Prices are copper per item, after the 5% auction cut.
Used by `tools/db.py sales` and `tools/db.py listings`.
"""
import csv
import io
import os

import char

KINDS = {"csvSales": "sale", "csvBuys": "buy", "csvExpired": "expired", "csvCancelled": "cancelled"}


def load(sv_dir):
    """[{kind, id, qty, price, other, player, time, source}] oldest first, or None without TSM data."""
    path = os.path.join(sv_dir, "TradeSkillMaster.lua")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        db = char.Parser(f.read()).assignments().get("TradeSkillMasterDB") or {}
    out = []
    for key, text in db.items():
        parts = str(key).split("@")  # r@<realm>@internalData@csvSales
        if parts[0] != "r" or parts[-1] not in KINDS or not isinstance(text, str):
            continue
        for r in csv.DictReader(io.StringIO(text)):
            bits = r["itemString"].split(":")
            if bits[0] != "i" or not bits[1].isdigit():
                continue
            out.append({"kind": KINDS[parts[-1]], "id": int(bits[1]), "qty": int(r["quantity"]),
                        "price": int(r.get("price") or 0), "other": r.get("otherPlayer"),
                        "player": r["player"], "time": int(float(r["time"])), "source": r.get("source")})
    return sorted(out, key=lambda e: e["time"])


def outcome(events, item_id, player, since):
    """{kind: (quantity, copper)} for a character's auctions of an item that ended after `since`."""
    out = {}
    for e in events or []:
        if e["id"] == item_id and e["player"].lower() == player.lower() and e["time"] >= since \
                and (e["kind"] in ("expired", "cancelled") or (e["kind"] == "sale" and e["source"] == "Auction")):
            q, c = out.get(e["kind"], (0, 0))
            out[e["kind"]] = (q + e["qty"], c + e["qty"] * e["price"])
    return out


def describe(result, money):
    return ", ".join(f"sold {q} for {money(c)} after the cut" if k == "sale" else f"{q} {k}"
                     for k, (q, c) in result.items())
