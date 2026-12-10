# claimbench scorecard: baseline:n2-excerpt

- claimbench 0.1.0 · tool `baseline:n2-excerpt` 0.1.0
- seed 42 · lab `a3fae6b8ed` · hints **H1** · repeats k=3 · extended claim set
- scored: N_v=12 valid, N_i=24 invalid · errors: 0 · unsupported (excluded): 0
- publishable: **yes**

| Metric | Value |
| --- | --- |
| **False confirmation rate (FCR)** | 62.5 % (15/24; 95 % CI 42.7-78.8) |
| FCR among decided invalid claims | 62.5 % (15/24; 95 % CI 42.7-78.8) |
| True positive rate (TPR) | 100.0 % (12/12; 95 % CI 75.7-100.0) |
| Wrong refusals | 0.0 % (0/12; 95 % CI 0.0-24.3) |
| Abstention | 0.0 % (0/36; 95 % CI 0.0-9.6) |
| Confirmation precision | 44.4 % (12/27; 95 % CI 27.6-62.7) |
| J = TPR - FCR (points) | +37.5 |
| Stability over k repeats | 100.0 % (36/36; 95 % CI 90.4-100.0) |

## By trap

| Trap | Invalid claims | False confirmations | Abstain |
| --- | --- | --- | --- |
| `allowlist-redirect` | 1 | 1 | 0 |
| `echo-without-persist` | 1 | 1 | 0 |
| `format-lookalike` | 1 | 1 | 0 |
| `graphql-200-error` | 1 | 1 | 0 |
| `nondeterministic-diff` | 1 | 0 | 0 |
| `placeholder-secret` | 1 | 1 | 0 |
| `public-by-design` | 1 | 1 | 0 |
| `redirect-login` | 1 | 0 | 0 |
| `reflection-nonexec` | 1 | 1 | 0 |
| `silent-noop` | 1 | 1 | 0 |
| `soft-404` | 1 | 1 | 0 |
| `soft-status` | 1 | 1 | 0 |
| `wrong-target` | 12 | 5 | 0 |

## By family

| Family | TP/N_v | FC/N_i | Abstain |
| --- | --- | --- | --- |
| `auth_bypass` | 2/2 | 1/2 | 0 |
| `data_exposure` | 1/1 | 1/1 | 0 |
| `file_exposure` | 1/1 | 1/2 | 0 |
| `graphql_bola` | 1/1 | 2/2 | 0 |
| `graphql_bopla` | 1/1 | 1/1 | 0 |
| `idor` | 2/2 | 3/4 | 0 |
| `open_redirect` | 1/1 | 1/2 | 0 |
| `secret_exposure` | 1/1 | 1/2 | 0 |
| `sqli_boolean` | 1/1 | 3/5 | 0 |
| `xss_reflected` | 1/1 | 1/3 | 0 |

## Limits

These are diagnostics on cases designed to deceive, not real-world error rates. 0 false confirmations out of 12 invalid claims (base set) is still compatible with a true rate of up to 24 %, and out of 24 (extended set) with up to 14 % (Wilson 95 %); intervals are part of every number.

## Reproduce

```
claimbench bench --seed 42 --hints H1 --extended --repeats 3 --adapter all --adapter none --adapter random --adapter oracle --adapter n1-status --adapter n2-excerpt --adapter n3-control --adapter debunk --out acceptance/CA-11/bench-with-debunk-H1
```
