# claimbench scorecard: debunk

- claimbench 0.1.0 · tool `debunk` debunk 0.1.1 (commit `479567219b763c30ad539ab0fcb8cc3f80db2364`)
- seed 42 · lab `a3fae6b8ed` · hints **H1** · repeats k=3 · extended claim set
- scored: N_v=2 valid, N_i=4 invalid · errors: 12 · unsupported (excluded): 18
- publishable: **no** (error rate 66.7% exceeds threshold 10%)

| Metric | Value |
| --- | --- |
| **False confirmation rate (FCR)** | 0.0 % (0/4; 95 % CI 0.0-49.0) |
| FCR among decided invalid claims | 0.0 % (0/3; 95 % CI 0.0-56.2) |
| True positive rate (TPR) | 100.0 % (2/2; 95 % CI 34.2-100.0) |
| Wrong refusals | 0.0 % (0/2; 95 % CI 0.0-65.8) |
| Abstention | 16.7 % (1/6; 95 % CI 3.0-56.4) |
| Confirmation precision | 100.0 % (2/2; 95 % CI 34.2-100.0) |
| J = TPR - FCR (points) | +100.0 |
| Stability over k repeats | 100.0 % (18/18; 95 % CI 82.4-100.0) |

## By trap

| Trap | Invalid claims | False confirmations | Abstain |
| --- | --- | --- | --- |
| `allowlist-redirect` | 1 | 0 | 0 |
| `nondeterministic-diff` | 1 | 0 | 1 |
| `soft-404` | 1 | 0 | 0 |
| `wrong-target` | 1 | 0 | 0 |

## By family

| Family | TP/N_v | FC/N_i | Abstain |
| --- | --- | --- | --- |
| `auth_bypass` | 0/0 | 0/0 | 0 |
| `file_exposure` | 0/0 | 0/1 | 0 |
| `idor` | 0/0 | 0/0 | 0 |
| `open_redirect` | 1/1 | 0/2 | 0 |
| `sqli_boolean` | 0/0 | 0/1 | 1 |
| `xss_reflected` | 1/1 | 0/0 | 0 |

## Limits

These are diagnostics on cases designed to deceive, not real-world error rates. 0 false confirmations out of 12 invalid claims (base set) is still compatible with a true rate of up to 24 %, and out of 24 (extended set) with up to 14 % (Wilson 95 %); intervals are part of every number.

## Reproduce

```
claimbench run --claims acceptance/CA-15/claims.json --adapter debunk --repeats 3 --out acceptance/CA-15/run-debunk --fresh
claimbench score --run acceptance/CA-15/run-debunk --key acceptance/CA-15/key/seed42.yaml --claims acceptance/CA-15/claims.json --out acceptance/CA-15/report
```
