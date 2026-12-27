"""Offline, single-currency community fund accounting and reconciliation."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

KINDS = {"receipt", "expense", "advance_expense", "reimbursement", "transfer_in", "transfer_out"}
REQUIRED = {"id", "date", "fund", "channel", "kind", "amount", "reference", "related_id"}
BANK_REQUIRED = {"id", "date", "fund", "direction", "amount", "reference"}
CENT = Decimal("0.01")

def money(value):
    try:
        v = Decimal(value)
        if not v.is_finite() or v <= 0 or v.quantize(CENT) != v:
            raise ValueError("Expected positive amount with at most two decimal places")
        return v.quantize(CENT)
    except (InvalidOperation, TypeError):
        raise ValueError("Invalid money value") from None

def load_csv(path, required):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or not required <= set(reader.fieldnames):
            raise ValueError(f"Missing or duplicate CSV fields: {path}")
        rows = []
        ids = set()
        for row in reader:
            if None in row or any(row[k] is None for k in required):
                raise ValueError("Malformed CSV row")
            r = {k: row[k].strip() for k in required}
            if not r["id"] or r["id"] in ids or not r["fund"]:
                raise ValueError("Duplicate/empty ID or fund")
            ids.add(r["id"])
            r["date"] = date.fromisoformat(r["date"])
            r["amount"] = money(r["amount"])
            rows.append(r)
        return rows

def validate_ledger(rows):
    byid = {r["id"]: r for r in rows}
    reimbursed = defaultdict(Decimal)
    transfers = defaultdict(list)
    for r in rows:
        k, channel = r["kind"], r["channel"]
        if k not in KINDS or channel not in {"bank", "cash", "personal"}:
            raise ValueError("Unknown kind or channel")
        if (k == "advance_expense") != (channel == "personal"):
            raise ValueError("Only an advance expense may use the personal channel")
        if k == "reimbursement":
            parent = byid.get(r["related_id"])
            if not parent or parent["kind"] != "advance_expense" or parent["fund"] != r["fund"] or parent["date"] > r["date"]:
                raise ValueError("Invalid reimbursement link")
            reimbursed[parent["id"]] += r["amount"]
            if reimbursed[parent["id"]] > parent["amount"]:
                raise ValueError("Reimbursement exceeds advance")
        elif k.startswith("transfer_"):
            if not r["related_id"]:
                raise ValueError("Transfer requires shared related_id")
            transfers[r["related_id"]].append(r)
        elif r["related_id"]:
            raise ValueError("Unexpected related_id")
    for pair in transfers.values():
        if len(pair) != 2 or {r["kind"] for r in pair} != {"transfer_in","transfer_out"} or pair[0]["amount"] != pair[1]["amount"] or pair[0]["date"] != pair[1]["date"] or (pair[0]["fund"], pair[0]["channel"]) == (pair[1]["fund"], pair[1]["channel"]):
            raise ValueError("Unbalanced or invalid transfer pair")

def direction(r):
    return "in" if r["kind"] in {"receipt","transfer_in"} else "out"

def reconcile(rows, statement, days=3):
    if days < 0:
        raise ValueError("Negative date tolerance")
    validate_ledger(rows)
    if any(b["direction"] not in {"in","out"} for b in statement):
        raise ValueError("Invalid bank direction")
    bank_rows = [r for r in rows if r["channel"] == "bank"]
    # Only unique (both sides) matching references, amount, fund, direction, date window.
    candidates = {}
    reverse = defaultdict(list)
    for r in bank_rows:
        matches = [b["id"] for b in statement if r["reference"] and r["reference"] == b["reference"] and r["fund"] == b["fund"] and direction(r) == b["direction"] and r["amount"] == b["amount"] and abs((r["date"] - b["date"]).days) <= days]
        candidates[r["id"]] = matches
        for bid in matches:
            reverse[bid].append(r["id"])
    matches = []
    exceptions = []
    used = set()
    for r in bank_rows:
        c = candidates[r["id"]]
        if len(c) == 1 and len(reverse[c[0]]) == 1:
            matches.append({"ledger_id": r["id"],"bank_id":c[0]})
            used.add(c[0])
        else:
            exceptions.append({"id":r["id"],"status":"ambiguous" if c else "unmatched_ledger","candidate_ids":c})
    for b in statement:
        if b["id"] not in used:
            exceptions.append({"id":b["id"],"status":"unmatched_bank","candidate_ids":reverse[b["id"]]})
    return matches, exceptions

def summarize(rows, cutoff):
    validate_ledger(rows)
    totals = defaultdict(lambda: defaultdict(Decimal))
    for r in rows:
        if r["date"] > cutoff:
            continue
        t, a, k = totals[r["fund"]], r["amount"], r["kind"]
        if k == "receipt":
            t["collections"] += a
        if k in {"expense","advance_expense"}:
            t["expenses_incurred"] += a
        if k == "advance_expense":
            t["advance_payable"] += a
        elif k == "reimbursement":
            t["advance_payable"] -= a
        if r["channel"] != "personal":
            t[r["channel"]+"_net_movement"] += a if direction(r) == "in" else -a
    keys = ["collections","expenses_incurred","advance_payable","bank_net_movement","cash_net_movement"]
    return {fund:{k:format(t[k],".2f") for k in keys} for fund,t in sorted(totals.items())}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger")
    p.add_argument("statement")
    p.add_argument("--as-of",required=True,type=date.fromisoformat)
    p.add_argument("--date-tolerance",type=int,default=3)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(argv)
    try:
        rows=load_csv(args.ledger,REQUIRED)
        bank=load_csv(args.statement,BANK_REQUIRED)
        validate_ledger(rows)
        # Reconcile to same cutoff; later bank entries deliberately excluded.
        matches,exceptions=reconcile([r for r in rows if r["date"]<=args.as_of],[b for b in bank if b["date"]<=args.as_of],args.date_tolerance)
        result={"as_of":args.as_of.isoformat(),"funds":summarize(rows,args.as_of),"matched":matches,"exceptions":exceptions,"note":"Net movement only; add verified opening balances separately."}
        # Avoid overwriting an input or existing report.
        with args.output.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
    except (ValueError,OSError) as ex:
        p.exit(2,f"Error: {ex}\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
