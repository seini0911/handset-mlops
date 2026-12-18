# Model card: handset-fraud

- **Purpose:** rank handset registrations for *human review*. It must not block a device by itself.
- **Data:** 20,000 **synthetic** rows from `src/handset/data.py`. No real IMEI, person, importer or operator.
- **Algorithm:** logistic regression or gradient boosting; the cheaper one on validation data wins.
- **Output:** score from 0 to 1 and a decision, `review` or `accept`.
- **Threshold:** chosen to minimise cost, assuming a missed fraud costs 10 times a needless review.

## Limits
- The results say nothing about real fraud. They show that the pipeline works.
- `channel` and `importer_flagged` could treat small traders unfairly. Before real use, compare error rates by group.
- Legal basis, data protection and an appeal process would be required before real use.
