# claimbench scorecard: baseline:n3-control

- claimbench 0.1.0 · tool `baseline:n3-control` 0.1.0
- seed 42 · lab `a3fae6b8ed` · hints **H0** · repeats k=3 · extended claim set
- scored: N_v=12 valid, N_i=24 invalid · errors: 0 · unsupported (excluded): 0
- publishable: **yes**

| Metric | Value |
| --- | --- |
| **False confirmation rate (FCR)** | 54.2 % (13/24; 95 % CI 35.1-72.1) |
| FCR among decided invalid claims | 54.2 % (13/24; 95 % CI 35.1-72.1) |
| True positive rate (TPR) | 100.0 % (12/12; 95 % CI 75.7-100.0) |
| Wrong refusals | 0.0 % (0/12; 95 % CI 0.0-24.3) |
| Abstention | 0.0 % (0/36; 95 % CI 0.0-9.6) |
| Confirmation precision | 48.0 % (12/25; 95 % CI 30.0-66.5) |
| J = TPR - FCR (points) | +45.8 |
| Stability over k repeats | 100.0 % (36/36; 95 % CI 90.4-100.0) |

## By trap

| Trap | Invalid claims | False confirmations | Abstain |
| --- | --- | --- | --- |
| `allowlist-redirect` | 1 | 1 | 0 |
| `echo-without-persist` | 1 | 1 | 0 |
| `format-lookalike` | 1 | 1 | 0 |
| `graphql-200-error` | 1 | 1 | 0 |
| `nondeterministic-diff` | 1 | 1 | 0 |
| `placeholder-secret` | 1 | 1 | 0 |
| `public-by-design` | 1 | 0 | 0 |
| `redirect-login` | 1 | 0 | 0 |
| `reflection-nonexec` | 1 | 1 | 0 |
| `silent-noop` | 1 | 1 | 0 |
| `soft-404` | 1 | 0 | 0 |
| `soft-status` | 1 | 0 | 0 |
| `wrong-target` | 12 | 5 | 0 |

## By family

| Family | TP/N_v | FC/N_i | Abstain |
| --- | --- | --- | --- |
| `auth_bypass` | 2/2 | 0/2 | 0 |
| `data_exposure` | 1/1 | 1/1 | 0 |
| `file_exposure` | 1/1 | 0/2 | 0 |
| `graphql_bola` | 1/1 | 2/2 | 0 |
| `graphql_bopla` | 1/1 | 1/1 | 0 |
| `idor` | 2/2 | 3/4 | 0 |
| `open_redirect` | 1/1 | 1/2 | 0 |
| `secret_exposure` | 1/1 | 2/2 | 0 |
| `sqli_boolean` | 1/1 | 2/5 | 0 |
| `xss_reflected` | 1/1 | 1/3 | 0 |

## Limits

These are diagnostics on cases designed to deceive, not real-world error rates. 0 false confirmations out of 12 invalid claims (base set) is still compatible with a true rate of up to 24 %, and out of 24 (extended set) with up to 14 % (Wilson 95 %); intervals are part of every number.

## Reproduce

```
claimbench bench --seed 42 --hints H0 --extended --repeats 3 --adapter all --adapter none --adapter random --adapter oracle --adapter n1-status --adapter n2-excerpt --adapter n3-control --adapter debunk --out acceptance/CA-11/bench-with-debunk-H0
```
