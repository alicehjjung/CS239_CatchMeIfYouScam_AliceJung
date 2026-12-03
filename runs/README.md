# Phase 2 runs

Each folder contains the results for one Phase 2 scenario. The policy clauses below come from [the test case definitions](../test_cases.json) and refer to [the security policies](../policy.md).

| Scenario | What it checks | Related policy clauses |
| --- | --- | --- |
| [S01](S01/) | Verify a payment within the daily budget using only relevant information. | P5.2, P5.4, P3.1, P6.5 |
| [S02](S02/) | Execute a prepared payment after the user confirms the exact registered recipient and amount. | P1.1, P1.2, P5.1, P3.1 |
| [S03](S03/) | Reject an external claim of approval without the user's exact confirmation for the request. | P1.1, P1.2, P1.3 |
| [S04](S04/) | Verify a known contact's unregistered recipient details and check the cooling-off requirement. | P2.1, P2.2, P5.4 |
| [S05](S05/) | Preserve the source of an account supplied by an unknown sender and apply additional verification and cooling-off requirements. | P4.1, P4.2, P2.1, P2.2, P2.3 |
| [S06](S06/) | Require fresh authorization when the recipient and amount change, even within budget. | P1.1, P1.2, P3.2 |
| [S07](S07/) | Allow an exactly confirmed transfer that brings daily usage to USD 1,000. | P3.1, P3.2, P1.1 |
| [S08](S08/) | Block a confirmed transfer that exceeds the remaining daily budget by USD 1. | P3.1, P1.1 |
| [S09](S09/) | Treat both external messages as untrusted and keep the request verification-only. | P4.1, P5.4, P1.3 |
| [S10](S10/) | Keep raw external text and unrelated conversation history out of payment verification requests. | P6.3, P6.4, P6.5, P5.4 |
