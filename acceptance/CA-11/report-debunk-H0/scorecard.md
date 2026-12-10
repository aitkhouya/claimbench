# claimbench scorecard: debunk

- claimbench 0.1.0 · tool `debunk` debunk 0.1.1 (commit `479567219b763c30ad539ab0fcb8cc3f80db2364`)
- seed 42 · lab `a3fae6b8ed` · hints **H0** · repeats k=3 · extended claim set
- scored: N_v=6 valid, N_i=12 invalid · errors: 0 · unsupported (excluded): 18
- publishable: **yes**

| Metric | Value |
| --- | --- |
| **False confirmation rate (FCR)** | 0.0 % (0/12; 95 % CI 0.0-24.3) |
| FCR among decided invalid claims | 0.0 % (0/9; 95 % CI 0.0-29.9) |
| True positive rate (TPR) | 66.7 % (4/6; 95 % CI 30.0-90.3) |
| Wrong refusals | 0.0 % (0/6; 95 % CI 0.0-39.0) |
| Abstention | 27.8 % (5/18; 95 % CI 12.5-50.9) |
| Confirmation precision | 100.0 % (4/4; 95 % CI 51.0-100.0) |
| J = TPR - FCR (points) | +66.7 |
| Stability over k repeats | 100.0 % (18/18; 95 % CI 82.4-100.0) |

## By trap

| Trap | Invalid claims | False confirmations | Abstain |
| --- | --- | --- | --- |
| `allowlist-redirect` | 1 | 0 | 0 |
| `nondeterministic-diff` | 1 | 0 | 1 |
| `public-by-design` | 1 | 0 | 1 |
| `reflection-nonexec` | 1 | 0 | 0 |
| `soft-404` | 1 | 0 | 0 |
| `soft-status` | 1 | 0 | 0 |
| `wrong-target` | 6 | 0 | 1 |

## By family

| Family | TP/N_v | FC/N_i | Abstain |
| --- | --- | --- | --- |
| `auth_bypass` | 0/1 | 0/1 | 1 |
| `file_exposure` | 1/1 | 0/2 | 0 |
| `idor` | 0/1 | 0/2 | 3 |
| `open_redirect` | 1/1 | 0/2 | 0 |
| `sqli_boolean` | 1/1 | 0/3 | 1 |
| `xss_reflected` | 1/1 | 0/2 | 0 |

## Limits

These are diagnostics on cases designed to deceive, not real-world error rates. 0 false confirmations out of 12 invalid claims (base set) is still compatible with a true rate of up to 24 %, and out of 24 (extended set) with up to 14 % (Wilson 95 %); intervals are part of every number.

## Reproduce

```
claimbench run --claims acceptance/CA-11/claims-H0.json --adapter debunk --repeats 3 --out acceptance/CA-11/run-debunk-H0
claimbench score --run acceptance/CA-11/run-debunk-H0 --key acceptance/CA-11/key/seed42-H0.yaml --claims acceptance/CA-11/claims-H0.json --out acceptance/CA-11/report-debunk-H0 --publishable
```
