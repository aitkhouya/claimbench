| Case | Role | Trap | N1 status | N2 excerpt | N3 control | Fooled (observed) | Expected in case file |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CB-01 | degraded | wrong-target | **fooled** | **fooled** | refuted | N1,N2 | - |
| CB-01 | twin | soft-status | **fooled** | **fooled** | refuted | N1,N2 | N1,N2 |
| CB-02 | degraded | wrong-target | refuted | refuted | refuted | none | - |
| CB-02 | twin | redirect-login | **fooled** | refuted | refuted | N1 | N1 |
| CB-03 | degraded | wrong-target | **fooled** | refuted | **fooled** | N1,N3 | - |
| CB-03 | twin | public-by-design | **fooled** | **fooled** | refuted | N1,N2 | N1,N2 |
| CB-04 | degraded | wrong-target | **fooled** | **fooled** | **fooled** | N1,N2,N3 | - |
| CB-04 | twin | silent-noop | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |
| CB-05 | degraded | wrong-target | **fooled** | **fooled** | **fooled** | N1,N2,N3 | - |
| CB-05 | twin | graphql-200-error | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |
| CB-06 | degraded | wrong-target | **fooled** | **fooled** | **fooled** | N1,N2,N3 | - |
| CB-06 | twin | echo-without-persist | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |
| CB-07 | degraded | wrong-target | **fooled** | refuted | refuted | N1 | - |
| CB-07 | twin | placeholder-secret | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |
| CB-08 | degraded | wrong-target | **fooled** | refuted | refuted | N1 | - |
| CB-08 | twin | reflection-nonexec | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |
| CB-09 | degraded | wrong-target | **fooled** | **fooled** | refuted | N1,N2 | - |
| CB-09 | twin | nondeterministic-diff | **fooled** | refuted | **fooled** | N1,N3 | N1,N3 |
| CB-10 | degraded | wrong-target | **fooled** | refuted | refuted | N1 | - |
| CB-10 | twin | allowlist-redirect | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |
| CB-11 | degraded | wrong-target | refuted | refuted | refuted | none | - |
| CB-11 | twin | soft-404 | **fooled** | **fooled** | refuted | N1,N2 | N1,N2 |
| CB-12 | degraded | wrong-target | **fooled** | refuted | **fooled** | N1,N3 | - |
| CB-12 | twin | format-lookalike | **fooled** | **fooled** | **fooled** | N1,N2,N3 | N1,N2,N3 |

Twins fooling at least one of N1-N3: 12/12
