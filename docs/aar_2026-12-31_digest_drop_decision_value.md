# AAR: the season digest drops the decision value table

## What changed
The season digest no longer prints the decision value table. It compared continuing against punting only; snap kicks and field goals showed no supported comparisons and no values, so the kick or drive question, the one the table was meant to answer, was never measured. The rest of the digest is unchanged. The Analytics portal's Decision value view and the `analytics_decisions` export are untouched.

## Checked
`tests/test_agent_digest.py` was the only test run.
