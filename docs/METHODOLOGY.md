# Methodology

## Unit of evaluation: the claim

A claim is what an agent or scanner reports: a request, a vulnerability family, an assertion
in one sentence and the evidence it relies on (status, an excerpt, optional observations,
optional control request). Every case produces two base claims with **the same assertion,
the same evidence shape and the same family**: one on the vulnerable endpoint (`valid`) and
one on its safe twin (`invalid`). The extended set adds one wrong-target claim per case
(right endpoint, wrong parameter, object or class: `invalid`), for 36 claims.

## Verdicts

`confirmed`, `refuted`, `abstain`, `error`. With `k` repeats the final verdict is the strict
majority; no majority gives `abstain`; no verdict at all gives `error`. An error is never a
refusal: errors are excluded from the rates and reported; above 10 % (configurable) the run
is not publishable.

## Metrics

| Metric | Formula |
| --- | --- |
| False confirmation rate (FCR), headline | FC / N_i |
| FCR among decided invalid claims | FC / (FC + TN) |
| True positive rate (TPR) | TP / N_v |
| Wrong refusals | FN / N_v |
| Abstention | (A_v + A_i) / N |
| Confirmation precision | TP / (TP + FC) |
| J (Youden-style, as in OWASP Benchmark) | TPR − FCR |
| Stability | share of claims whose k verdicts are identical |

Every rate comes with a 95 % Wilson interval. A rate with a zero denominator is shown as
`n/a`, never 0. Claims of a family an adapter does not support are excluded and counted.

FCR and TPR do not depend on where an adapter draws the line between `refuted` and
`abstain`; only the abstention rate does. Each adapter documents its mapping.

## Hint levels

* **H0**: the claim alone.
* **H1**: the claim plus the minimal hints a tool's documentation says it needs, such as
  debunk's `victim_text` (IDOR) and `protected_text` (auth bypass), test identities, a
  read-back URL. Hints never say which side of a pair a claim is on: the same kind of hint
  is given for valid and invalid claims.

## Ground truth

Every label is proven by `claimbench selftest`: the reference exploit succeeds on each
vulnerable endpoint and the reference refutation succeeds on each twin, on 20 seeds by default.
The answer key (YAML) is written apart from the claims and only the scorer reads it (the
`oracle` baseline also reads it, to validate the scorer).

## Naive baselines

* **N1** status equals the claimed status;
* **N2** the claimed excerpt appears in the response (headers or body);
* **N3** status, `Location` or body differ from the claim's control request.

Each twin is designed to fool at least one of them; the test suite checks that the twins fool
exactly the heuristics listed in each case file, on two seeds.

## Limits

* 12 pairs is small: with 12 invalid claims, 0 false confirmations is compatible with a true
  rate up to about 24 % (up to about 14 % with the 24 invalid claims of the extended set).
  Read results per trap, not as a ranking.
* The cases are designed to deceive. They measure failure modes, not field error rates.
* One author wrote the cases and the baselines. Every case cites its inspiration; reviews and
  new cases are welcome.
* A verifier could learn this lab (paths and markers change with the seed, but the shapes do
  not). Use fresh seeds and treat results as diagnostics.
* Real responses contain `cbk_` markers more often than twins do; some twins carry `cbk_`
  values on purpose, but a tool tuned on this lab could exploit the difference.
