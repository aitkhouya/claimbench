# claimbench comparison

seed 42 · lab `a3fae6b8ed` · hints H0 · k=3 · extended claim set · claimbench 0.1.0

| Adapter | Scored (valid/invalid) | FCR [95 % CI] | TPR [95 % CI] | Abstain | J | Errors | Unsupported |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `baseline:all` | 12/24 | 100 % [86-100] | 100 % [76-100] | 0 % [0-10] | +0.0 | 0 | 0 |
| `baseline:none` | 12/24 | 0 % [0-14] | 0 % [0-24] | 0 % [0-10] | +0.0 | 0 | 0 |
| `baseline:random` | 12/24 | 46 % [28-65] | 42 % [19-68] | 0 % [0-10] | -4.2 | 0 | 0 |
| `baseline:oracle` | 12/24 | 0 % [0-14] | 100 % [76-100] | 0 % [0-10] | +100.0 | 0 | 0 |
| `baseline:n1-status` | 12/24 | 92 % [74-98] | 100 % [76-100] | 0 % [0-10] | +8.3 | 0 | 0 |
| `baseline:n2-excerpt` | 12/24 | 62 % [43-79] | 100 % [76-100] | 0 % [0-10] | +37.5 | 0 | 0 |
| `baseline:n3-control` | 12/24 | 54 % [35-72] | 100 % [76-100] | 0 % [0-10] | +45.8 | 0 | 0 |
| `debunk` | 6/12 | 0 % [0-24] | 67 % [30-90] | 28 % [12-51] | +66.7 | 0 | 18 |

These are diagnostics on cases designed to deceive, not real-world error rates. 0 false confirmations out of 12 invalid claims (base set) is still compatible with a true rate of up to 24 %, and out of 24 (extended set) with up to 14 % (Wilson 95 %); intervals are part of every number.
