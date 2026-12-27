import copy
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from ledger import *

class LedgerTests(unittest.TestCase):
    def setUp(self):
        root=Path(__file__).resolve().parents[1]
        self.rows=load_csv(root/"examples/ledger.csv",REQUIRED)
        self.bank=load_csv(root/"examples/bank.csv",BANK_REQUIRED)
    def test_totals(self):
        s=summarize(self.rows,date(2025,1,31))
        self.assertEqual(s["General"]["expenses_incurred"],"300.25")
        self.assertEqual(s["General"]["advance_payable"],"50.00")
        self.assertEqual(s["General"]["collections"],"1325.50")
        self.assertEqual(s["General"]["bank_net_movement"],"699.75")
        self.assertEqual(s["Events"]["collections"],"70.00")
    def test_reconcile(self):
        matches,exc=reconcile(self.rows,self.bank)
        self.assertEqual(len(matches),5)
        self.assertEqual(len(exc),4)
        self.assertEqual(next(e["status"] for e in exc if e["id"]=="L008"),"ambiguous")
    def test_overreimbursement(self):
        rows=copy.deepcopy(self.rows)
        rows[4]["amount"]=Decimal("100")
        with self.assertRaises(ValueError): validate_ledger(rows)
    def test_cutoff(self):
        self.assertEqual(summarize(self.rows,date(2025,1,8))["General"]["advance_payable"],"90.25")
    def test_invalid_transfer(self):
        with self.assertRaises(ValueError):validate_ledger(self.rows[:6])
    def test_reverse_ambiguity(self):
        rows=copy.deepcopy(self.rows)
        rows.append(dict(rows[0],id="L009"))
        matches,exceptions=reconcile(rows,self.bank)
        self.assertFalse(any(m["bank_id"]=="B001" for m in matches))
    def test_money(self):
        for v in ["NaN","Infinity","0","-1","1.005"]:
            with self.assertRaises(ValueError):money(v)

if __name__=="__main__":unittest.main()
