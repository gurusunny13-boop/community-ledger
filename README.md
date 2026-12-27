# Community Ledger (prototype v0.1.0)

Offline reconciliation and fund summaries for small volunteer-managed associations. It tracks collections, direct expenses, volunteer-paid advances, reimbursements, internal transfers and bank reconciliation without double-counting the underlying expense. No account connection, cloud service or personal data is required.

## Quick start
Python 3.10+; standard library only.
```sh
python ledger.py examples/ledger.csv examples/bank.csv --as-of 2025-01-31 --output demo-report.json
python -m unittest discover -s tests -v
```
All example transactions are fictitious. Output includes collections, incurred expenses, outstanding advance liability, bank/cash net movement, explicit matched IDs and exceptions. Ledger net movement is NOT a bank balance or an audited financial statement. Add separately verified opening balances and reconcile exceptions manually. Existing reports are not overwritten.

## CSV inputs
Ledger columns: id,date,fund,channel,kind,amount,reference,related_id. Dates ISO YYYY-MM-DD; amounts positive decimal, at most two places; one currency per run, no fx conversion. Funds are accounting buckets, not necessarily bank accounts. Use bank, cash or personal as channel; personal only for advance_expense. Transfer pairs require shared related_id, equal positive amount, same date and distinct fund/channel buckets. Reimbursements link to the original advance ID; count as bank/cash outflow but not another expense.

Bank columns: id,date,fund,direction,amount,reference. Direction in/out. For safe automatic matching, fund, amount, direction, exact nonblank reference, and date tolerance (default 3 days) must agree uniquely in BOTH datasets. Duplicate or missing references stay exceptions. Both sides respect as-of cutoff. No guessed matches, split transactions or amount-only matching.

## Privacy and limitations
Run on your own computer. Never commit real bank statements, receipts, contacts, personal data, or tokens. Input and output CSV/JSON outside the examples folder should remain local. This early prototype has no accounting certification, no tax filing functionality and no verified external users. It does not enforce approval controls or bank balances. Review results before relying on them.

## Roadmap
CSV import adapters, month-by-month opening/closing balance validation, configurable categories, accessible printable summaries, test fixtures for partial reconciliation and genuine community feedback. Contributions welcome once released.
