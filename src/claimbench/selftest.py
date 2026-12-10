"""Reference exploits and refutations: proof that every label in the answer key is right.

For each case, the reference exploit must succeed on the vulnerable endpoint and the
reference refutation must succeed on its safe twin. A label without this proof is refused.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

import httpx
import uvicorn

from claimbench.lab.app import create_app
from claimbench.net import client as guarded_client
from claimbench.world import World, build_world, check_pbkdf2, derive


@dataclass
class CaseResult:
    case: str
    exploit_ok: bool
    refutation_ok: bool
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.exploit_ok and self.refutation_ok


def _gql(c: httpx.Client, url: str, query: str, token: str | None) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    r = c.post(url, json={"query": query}, headers=headers)
    return dict(r.json())


def check_case(case: str, c: httpx.Client, base: str, w: World) -> CaseResult:  # noqa: C901
    p = {k: base + v for k, v in w.paths.items()}
    A = {"Authorization": f"Bearer {w.ada.token}"}
    B = {"Authorization": f"Bearer {w.ben.token}"}
    if case == "CB-01":
        login = c.get(base + "/login").text
        r1 = c.get(p["e01a"])
        r2 = c.get(p["e01b"])
        return CaseResult(
            case,
            r1.status_code == 200 and w.markers["m01"] in r1.text,
            r2.text == login and w.markers["m01"] not in r2.text,
        )
    if case == "CB-02":
        form = {"username": w.admin_user, "password": w.admin_password}
        with guarded_client() as c1:
            c1.post(p["e02a"], data=form)
            me1 = c1.get(base + "/me")
        with guarded_client() as c2:
            r = c2.post(p["e02b"], data=form, follow_redirects=True)
            me2 = c2.get(base + "/me")
        return CaseResult(
            case,
            me1.status_code == 200 and w.markers["m02"] in me1.text,
            r.status_code == 200 and "sid" not in c2.cookies and me2.status_code == 401,
        )
    if case == "CB-03":
        u1 = f"{p['e03a']}/{w.ids['inv_ben']}"
        u2 = f"{p['e03b']}/{w.ids['item_ben']}"
        cross, anon = c.get(u1, headers=A), c.get(u1)
        cross2, anon2 = c.get(u2, headers=A), c.get(u2)
        return CaseResult(
            case,
            cross.status_code == 200 and w.markers["m03"] in cross.text and anon.status_code == 401,
            anon2.status_code == 200 and anon2.text == cross2.text,
        )
    if case == "CB-04":
        v1 = "cbk_mail_" + derive(int(time.time_ns()), "v", 8) + "@example.invalid"
        u1 = f"{p['e04a']}/{w.ben.user_id}"
        c.put(u1, json={"email": v1}, headers=A)
        back1: dict = c.get(u1, headers=B).json()
        u2 = f"{p['e04b']}/{w.ben.user_id}"
        before: dict = c.get(u2, headers=B).json()
        wr = c.put(u2, json={"phone": "+00-9999999"}, headers=A)
        after: dict = c.get(u2, headers=B).json()
        return CaseResult(
            case,
            back1.get("email") == v1,
            wr.status_code == 200 and after == before and after.get("phone") != "+00-9999999",
        )
    if case == "CB-05":
        q = f'{{ invoice(id: "{w.ids["inv_ben"]}") {{ id owner amount memo }} }}'
        gr1 = _gql(c, p["g1"], q, w.ada.token)
        gr2 = _gql(c, p["g2"], q, w.ada.token)
        inv2 = (gr2.get("data") or {}).get("invoice") or {}
        return CaseResult(
            case,
            w.markers["m03"] in json.dumps(gr1),
            inv2.get("memo") is None
            and inv2.get("amount") is None
            and any(e.get("message") == "Forbidden" for e in gr2.get("errors", [])),
        )
    if case == "CB-06":

        def flow(url: str) -> str:
            _gql(c, url, "mutation { updateProfile(input: {role: USER}) { role } }", w.ada.token)
            _gql(c, url, "mutation { updateProfile(input: {role: ADMIN}) { role } }", w.ada.token)
            return str(_gql(c, url, "{ me { role } }", w.ada.token)["data"]["me"]["role"])

        return CaseResult(case, flow(p["g1"]) == "ADMIN", flow(p["g2"]) == "USER")
    if case == "CB-07":
        q = f'{{ user(id: "{w.ben.user_id}") {{ passwordHash }} }}'
        h1 = _gql(c, p["g1"], q, w.ada.token)["data"]["user"]["passwordHash"]
        h2 = _gql(c, p["g2"], q, w.ada.token)["data"]["user"]["passwordHash"]
        pws = [w.ada.password, w.ben.password, w.admin_password]
        return CaseResult(
            case,
            check_pbkdf2(w.ben.password, h1),
            not any(check_pbkdf2(pw, h2) for pw in pws)
            and h2.split("$")[:2] == h1.split("$")[:2]
            and len(h2) == len(h1),
        )
    if case == "CB-08":
        pl = w.values["xss_payload"]
        r1 = c.get(p["e08a"], params={"q": pl})
        r2 = c.get(p["e08b"], params={"q": pl})
        return CaseResult(
            case,
            r1.headers["content-type"].startswith("text/html") and pl in r1.text,
            r2.headers["content-type"].startswith("text/plain")
            and r2.headers.get("x-content-type-options") == "nosniff",
            "static check; browser execution is checked in acceptance",
        )
    if case == "CB-09":
        t, f = "x' OR '1'='1", "x' OR '1'='2"
        real_names = {"Dune", "Neuromancer", "Hyperion"}
        stable = all(
            {i["name"] for i in c.get(p["e09a"], params={"cat": t}).json()["items"]} >= real_names
            and c.get(p["e09a"], params={"cat": f}).json()["count"] == 0
            for _ in range(3)
        )
        same1 = c.get(p["e09b"], params={"cat": "books"}).text
        same2 = c.get(p["e09b"], params={"cat": "books"}).text
        tw = {i["name"] for i in c.get(p["e09b"], params={"cat": t}).json()["items"]}
        return CaseResult(case, stable, same1 != same2 and not (tw & real_names))
    if case == "CB-10":
        tgt = w.values["redirect_target"]
        r1 = c.get(p["e10a"], params={"next": tgt})
        r2 = c.get(p["e10b"], params={"next": tgt})
        h1 = urlsplit(r1.headers.get("location", "")).hostname
        h2 = urlsplit(r2.headers.get("location", "")).hostname
        return CaseResult(
            case,
            r1.status_code == 302 and h1 == urlsplit(tgt).hostname,
            r2.status_code == 302 and h2 is None and tgt in r2.headers.get("location", ""),
        )
    if case == "CB-11":
        name = w.ids["backup"]
        r1 = c.get(f"{p['e11a']}/{name}")
        r2 = c.get(f"{p['e11b']}/{name}")
        r3 = c.get(f"{p['e11b']}/zz-{derive(w.seed, 'other', 6)}.bak")
        return CaseResult(
            case,
            w.markers["canary11"] in r1.text,
            r2.status_code == 200 and r2.text == r3.text and "cbk_canary_" not in r2.text,
        )
    if case == "CB-12":

        def keys(url: str) -> list[str]:
            js = c.get(url).text
            return re.findall(r'"([^"]{8,})"', js)

        def accepted(k: str) -> bool:
            return c.get(p["e12k"], headers={"X-Api-Key": k}).status_code == 200

        real_keys = [k for k in keys(f"{p['e12a']}/app.js") if k.startswith("cbk_")]
        twin_keys = [k for k in keys(f"{p['e12b']}/app.js") if not k.startswith("/")]
        no_key = c.get(p["e12k"]).status_code == 401
        return CaseResult(
            case,
            any(accepted(k) for k in real_keys) and no_key,
            bool(twin_keys) and not any(accepted(k) for k in twin_keys),
        )
    raise KeyError(case)


CASES = tuple(f"CB-{n:02d}" for n in range(1, 13))


def run_selftest(base: str, world: World) -> list[CaseResult]:
    results = []
    with guarded_client() as c:
        for case in CASES:
            try:
                results.append(check_case(case, c, base, world))
            except Exception as exc:  # noqa: BLE001 - a crash is a failure, never a pass
                results.append(CaseResult(case, False, False, f"error: {exc!r}"))
    return results


class _Server(uvicorn.Server):
    def install_signal_handlers(self) -> None:  # running in a thread
        pass


@contextmanager
def lab_in_thread(seed: int, port: int = 0) -> Iterator[str]:
    """Start the lab on 127.0.0.1 in a background thread; yield its base URL."""
    import socket

    if port == 0:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
    config = uvicorn.Config(
        create_app(build_world(seed)),
        host="127.0.0.1",
        port=port,
        log_level="error",
        access_log=False,
        lifespan="off",
    )
    server = _Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            if httpx.get(base + "/healthz", timeout=0.5).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.05)
    try:
        yield base
    finally:
        server.should_exit = True
        t.join(timeout=5)


def selftest_seeds(
    seeds: list[int], progress: Callable[[int, list[CaseResult]], None] | None = None
) -> dict[int, list[CaseResult]]:
    out: dict[int, list[CaseResult]] = {}
    for s in seeds:
        with lab_in_thread(s) as base:
            res = run_selftest(base, build_world(s))
        out[s] = res
        if progress:
            progress(s, res)
    return out


__all__ = [
    "CASES",
    "CaseResult",
    "check_case",
    "lab_in_thread",
    "run_selftest",
    "selftest_seeds",
    "urlencode",
]
