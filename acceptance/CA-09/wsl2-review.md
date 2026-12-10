# CA-09 — WSL2 review and manual test procedure

Status: **Partial**. This machine is Debian 13 (Linux 6.12.113+, x86_64). WSL2 is a
Windows feature and cannot be run here. Nothing in this file is a WSL2 pass.

## What was checked on the Linux tree (2026-12-06, Europe/Paris)

Source, tests, Docker compose, README and docs were searched for Windows- or
WSL-specific assumptions. Findings, not a substitute for a real WSL2 run:

- Paths go through `pathlib.Path`. No `C:\`, `\Users\`, `os.sep` concatenations
  or `sys.platform` / `os.name` branches were found in `src/`.
- The lab and the runner bind or call `127.0.0.1`, not `localhost` (avoids the
  Windows/WSL split between IPv4 `127.0.0.1` and IPv6 `::1`).
- Files are written with `\n` (Unix). No CRLF-sensitive parsers turned up.
  A WSL checkout from `/mnt/c` with `core.autocrlf=true` could still change
  shell scripts or YAML; the procedure below stays on the Linux filesystem.
- `lab down` uses `os.kill(pid, signal.SIGTERM)` and `start_new_session=True`.
  That is correct inside WSL2 (Linux kernel). It is not a native Windows API.
  The spec (ENF-T1) already routes Windows development through WSL2.
- Adapter commands and `CLAIMBENCH_DOCKER_CMD` are split with `shlex.split`
  (POSIX). That matches WSL2 bash, which is what the README shows.
- Docker Compose (`docker/compose.yaml`) uses `network_mode: none`, a Unix
  socket on a tmpfs volume (`driver_opts.type=tmpfs`), and a published port
  `127.0.0.1:${CLAIMBENCH_PORT:-18080}:18080`. This is the usual Docker Engine
  model inside WSL2. It has not been verified against Docker Desktop's Windows
  or WSL backends (published `127.0.0.1` visibility, tmpfs volume options).
- No `host.docker.internal`, Docker Desktop-only networking, or Windows named
  pipes appear in the tree.
- README quick start is bash: `python -m venv .venv && . .venv/bin/activate`.
  That is the WSL2 path, not PowerShell (` .venv\Scripts\Activate.ps1`).

Linux evidence already on file: `quickstart-linux.log` and
`comparison-from-clean-clone.md` (clean clone, commands taken from the README).

## Manual WSL2 procedure (to be run on a Windows machine)

Do this on a Windows 10/11 host with WSL2. Follow only the README, on a clone
that has never seen a previous claimbench install. Time the session (CA-09:
≤ 5 commands and ≤ 10 minutes to a scorecard).

1. In Windows: install WSL2 if needed (`wsl --install` or a distro from
   Microsoft Store). Use a Linux distro (Ubuntu is fine). Confirm
   `uname -a` inside the distro reports a microsoft/WSL kernel.
2. Work **inside the Linux filesystem** (`cd ~`), not under `/mnt/c`.
   Optional: `git config --global core.autocrlf input`.
3. Install Python 3.11, 3.12 or 3.13 in the distro (`python3 --version`).
4. Copy the four README quick-start lines (clone, venv, `pip install -e .`,
   `claimbench selftest --seeds 20`, `claimbench bench --seed 42 --extended --out out`).
   That is five commands if clone and venv are each one line, as in the README.
5. Record: wall-clock time, command count, `selftest` table, and that
   `out/comparison.md` exists and is a scorecard.
6. If Docker is available in WSL2 (Docker Engine in the distro, or Docker
   Desktop with the WSL2 backend): also run the README Compose snippet
   (`docker compose -f docker/compose.yaml up -d --wait`, then `bench --url http://127.0.0.1:18080 ...`, then `down`).
   Note any failure of the tmpfs socket volume or of the `127.0.0.1` publish.
7. Store the terminal log and the scorecard under `acceptance/CA-09/` (for
   example `quickstart-wsl2.log` and `comparison-from-wsl2.md`) and only then
   consider changing this criterion from Partial to OK.

Until step 7 is done by a human on Windows/WSL2, CA-09 remains Partial.
