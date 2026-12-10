# Acceptance journal: claimbench 0.1.0

- Date: 2026-12-06, 00:50 to 01:25 CET; follow-up 22:40 to 22:51 CET (Europe/Paris).
- Machine: Debian 13, 8 vCPU, 15 GiB RAM, Python 3.13.5, also 3.11.18 and 3.12.16 (uv) in the follow-up. Docker 26.1.5 was available in the first session; the follow-up had no Docker daemon. Details are in `00-environment.txt`.
- Code: commits 8b91e50 to 02286d7 for the first session (publishable run in a clean clone at 00ab29d). The follow-up starts from 0d9efaf and adds local commits only; nothing was pushed.

| CA | Status | Evidence |
| --- | --- | --- |
| CA-01 lab start | OK | Native in 0.35 s; Docker `up --wait` in 3.5 to 3.7 s; port 18080 (`CA-01/`) |
| CA-02 selftest | OK | 240/240 checks on 20 seeds, 3 repeats with no flaky result; Docker lab OK; claim counts 24/36; CB-08 runs in Chrome (`CA-02/`) |
| CA-03 scorer | OK | 16 frozen datasets checked to 1e-9; hypothesis with 200 to 250 examples (`CA-03/`) |
| CA-04 baselines and traps | OK | all 100/100, none 0/0, oracle 0/100; 12/12 twins fool N1, N2 or N3 (`CA-04/`) |
| CA-05 reproducibility | OK | Two runs give identical results; claims and keys are byte-identical (`CA-05/`) |
| CA-06 loopback and isolation | OK | Non-loopback connection refused; the lab container has only `lo`, and both DNS and TCP fail; example.com refused (`CA-06/`) |
| CA-07 quality | OK | 106 tests; coverage 90 % overall, scorer 97 %, generator 100 %; ruff and mypy strict clean (`CA-07/`) |
| CA-08 CI | OK (local stand-in) | ruff, mypy, schemas, pytest, selftest and bench green on 3.11.18, 3.12.16 and 3.13.5 in 52–57 s; coverage 90 %; workflow matrix already 3.11–3.13; unshare netns: no DNS/TCP egress. GitHub Actions has not been run (`CA-08/`) |
| CA-09 quickstart | Partial | Linux clean clone: 5 commands in 26.5 s, with a warm pip cache; WSL2 not tested and cannot be tested on this Linux box (`CA-09/STATUS.txt`, `CA-09/wsl2-review.md`) |
| CA-10 schemas and leaks | OK | 3,192 documents valid; 144 claims scanned with 0 leaks (`CA-10/`) |
| CA-11 debunk | OK | H0 and H1 runs, 18 claims excluded and counted, 0 crashes; broken adapters give `error`; 5 raw verdicts reviewed (`CA-11/`) |
| CA-12 publishable | OK | Complete manifest in a clean clone; a dirty tree is refused; Wilson intervals present; no absolute wording (`CA-12/`) |
| CA-13 hardening | OK | uid 10001, read-only rootfs, CapDrop ALL, no-new-privileges, no docker.sock (`CA-13/`) |
| CA-14 performance | OK | P2 6.3 s; P3 10k verdicts in 0.012 s; P4 5.8 s; image 170 MB; about 39 MiB per container (`CA-14/`) |
| CA-15 no silent zero | OK | Lab stopped: 36 errors and no refuted verdict after the stop; `--publishable` refuses (`CA-15/`) |

## Follow-up, 2026-12-06 22:40–22:51 CET (Europe/Paris)

Local matrix (acceptance/tools/local_matrix.sh) on Python 3.11.18, 3.12.16 and 3.13.5:
each run finished in 52–57 s with 100 passed, 1 skipped (`test_debunk_live`, `DEBUNK_BIN` unset),
5 docker tests deselected, coverage 90 % (1651 statements, 172 missed, 89.58 %).
selftest proved all 12 pairs on 20 seeds; bench figures match the README example.
No version incompatibility, no change to product code. An unshare -rn pytest on 3.12
showed dns-fail/tcp-fail and 99 passed, with the extra expected skip when no non-loopback
interface exists. GitHub Actions has not been executed (no remote).

A full pytest on 3.13.5 with no marker filter, this session: 100 passed, 6 skipped
(1 debunk + 5 docker; no Docker daemon on the box now). The 106-pass figure in CA-07
was measured earlier when Docker and debunk were available.

WSL2 cannot be run here. A source review and a manual procedure are in `CA-09/`.
The criterion stays Partial. It is not a pass.

Public docs were skimmed for wording that should not appear in a public portfolio
and for personal machine details; example numbers still match measured runs.
The README quick start now states Python 3.11+.

## Follow-up, 2026-12-10 02:03–02:20 CET (Europe/Paris)

Full pytest on Python 3.13.5 with `DEBUNK_BIN` set (debunk 0.1.1): 101 passed, 5 skipped.
The 5 skips are the Docker tests (`tests/test_docker.py`): the Docker client is installed,
but this user cannot reach the daemon socket (permission denied), and there is no rootless
socket. This machine has no Docker. So the 5 Docker tests were not re-run in this session.

A review sheet for the 5 randomly drawn debunk verdicts is in `REVUE_VERDICTS.md` (and a
phone-readable `REVUE_VERDICTS.pdf`.)
The journal paragraph that listed wording to avoid has been reworded so that wording is no
longer written here. Local machine paths in the acceptance logs were replaced by `<repo>` and
`<home>`. This public export starts from a fresh git history, so no earlier commit is included.

## Human sign-off

The owner read this journal and signed it below.
The owner reviewed the 5 sampled verdicts and approved them on 2026-12-10.

Name, date: Noureddine Ait Khouya, 2026-12-10 (5/5 verdicts reviewed OK in REVUE_VERDICTS.md; signed by the owner via chat approval)
