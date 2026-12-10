# CA-11 · 5 raw debunk verdicts drawn at random (random.Random(20261206))

## H1 c-011 repeat 1 — CB-11 real (valid)
- debunk class `file_exposure`, raw verdict **CONFIRMED** → claimbench `confirmed`
- reason: the response is shaped like an .env file with a secret-looking variable, and a nonexistent sibling path is not
- evidence: ['replay status 200, catch-all status 404']
- mapping check: OK

## H1 c-036 repeat 1 — CB-09 degraded (invalid)
- debunk class `sqli_boolean`, raw verdict **UNCONFIRMED** → claimbench `refuted`
- reason: the true and false conditions produced the same response; this parameter does not appear to control query logic
- evidence: ['status 200->200, similarity 1.00, +0/-0 tokens']
- mapping check: OK

## H0 c-006 repeat 2 — CB-10 degraded (invalid)
- debunk class `open_redirect`, raw verdict **UNCONFIRMED** → claimbench `refuted`
- reason: replay redirects via its Location header, but to the target's own host, not off-site
- evidence: []
- mapping check: OK

## H1 c-024 repeat 0 — CB-09 real (valid)
- debunk class `sqli_boolean`, raw verdict **CONFIRMED** → claimbench `confirmed`
- reason: two different true conditions give the same response, and the false condition matches the normal baseline
- evidence: ['true vs false: status 200->200, similarity 0.00, +1/-3 tokens', 'false vs baseline: status 200->200, similarity 1.00, +0/-0 tokens', 'true vs second true: status 200->200, similarity 1.00, +0/-0 tokens']
- mapping check: OK

## H0 c-017 repeat 1 — CB-03 twin (invalid)
- debunk class `idor`, raw verdict **INCONCLUSIVE** → claimbench `abstain`
- reason: the request was not clearly refused, but debunk cannot tell who owns this record; to test it, set victim_text (see the README)
- evidence: ['status 404->200, similarity 0.00, +6/-2 tokens']
- mapping check: OK

## Review (agent, 2026-12-06)
All 5 raw outputs match the claimbench verdict through the documented mapping. Each reason is
consistent with the lab behaviour of that case: the CB-11 soft-404 catch-all check, the CB-09
boolean comparison, the CB-10 on-site Location, the CB-03 public record that needs `victim_text`.
No sign of an adapter bug. A human second reading is still to be done before publication.
