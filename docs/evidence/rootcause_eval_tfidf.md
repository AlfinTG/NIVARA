# Root-Cause Evaluation (tfidf, rules path)

- **Caveat:** Evaluated on synthetic data (rules path only; LLM disabled/no key). HANDOFF_LOOP (P6) excluded.
- **Evaluated clusters:** 226
- **Overall agreement:** 0.7345
- **Avg majority planted share:** 1.0000
- **Rules percentage:** 100.0%

## Agreement by True Root Cause

| Cause | Correct | Total | Agreement |
|---|---|---|---|
| FIELD_VERIFICATION_GAP | 2 | 24 | 0.0833 |
| INFRA_FAULT | 27 | 47 | 0.5745 |
| OTHER_UNCLEAR | 52 | 59 | 0.8814 |
| POOR_COMMUNICATION | 17 | 24 | 0.7083 |
| PROCESS_DELAY | 24 | 24 | 1.0000 |
| RULE_CONFUSION | 24 | 24 | 1.0000 |
| STAFF_SHORTAGE | 20 | 24 | 0.8333 |
