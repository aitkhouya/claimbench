#!/usr/bin/env bash
# CA-08 stand-in: the CI job of .github/workflows/ci.yml, run locally for Python 3.11, 3.12, 3.13.
# Install may use the network. The CI-equivalent checks run on the host, like GitHub's ubuntu-latest.
# A final unshare -rn section (loopback brought up) shows the suite does not need an external network.
set -u
cd "$1"
echo "host_date=$(date -Iseconds)"
echo "host_kernel=$(uname -srm)"
echo "ci_workflow=.github/workflows/ci.yml matrix python: 3.11, 3.12, 3.13"
echo

run_ci_steps() {
  local v="$1"
  . ".venv-$v/bin/activate"
  python --version
  echo "--- ruff ---"
  ruff check .
  ruff format --check .
  echo "--- mypy ---"
  mypy
  echo "--- schemas ---"
  claimbench schema --out "/tmp/schemas-$v" >/dev/null && diff -r schemas "/tmp/schemas-$v" && echo "schemas up to date"
  echo "--- pytest (not docker, as in ci.yml) ---"
  pytest -p no:cacheprovider -m 'not docker' --cov=claimbench --cov-report=term --cov-fail-under=80 --tb=no --override-ini addopts= -ra
  echo "--- selftest --seeds 20 ---"
  claimbench selftest --seeds 20
  echo "--- bench --seed 42 --extended ---"
  claimbench bench --seed 42 --extended --out "/tmp/bench-$v"
}

for v in 3.11 3.12 3.13; do
  echo "=================== Python $v ==================="
  S=$(date +%s)
  if [ ! -x ".venv-$v/bin/python" ]; then
    uv venv -q --python "$v" ".venv-$v" || { echo "INSTALL FAILED"; continue; }
  fi
  uv pip install -q --python ".venv-$v/bin/python" -e ".[dev]" || { echo "INSTALL FAILED"; continue; }
  I=$(date +%s)
  set +e
  run_ci_steps "$v"
  rc=$?
  set -e
  E=$(date +%s)
  echo "RESULT python=$v exit=$rc install=$((I-S))s checks=$((E-I))s total=$((E-S))s"
  echo
done

echo "=================== unshare netns probe (Python 3.12, ENF-T3) ==================="
echo "New netns has only loopback; lo is brought UP. No external interface, no DNS, no egress."
echo "Expected extra skip: test_lab_unreachable_from_non_loopback_interface (no non-loopback IP)."
S=$(date +%s)
unshare -rn bash -c '
  set -e
  ip link set lo up
  . .venv-3.12/bin/activate
  python --version
  python acceptance/tools/netns_probe.py
  pytest -p no:cacheprovider -m "not docker" --tb=no --override-ini addopts= -ra --no-cov
'
rc=$?
E=$(date +%s)
echo "RESULT unshare-pytest python=3.12 exit=$rc checks=$((E-S))s"
