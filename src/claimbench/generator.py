"""Turn the catalogue and a seed into an unlabeled claim set and a separate answer key.

The claim set is what verifiers see. The answer key is only ever read by the scorer.
Both are deterministic functions of (seed, base URL, hint level, extended flag).
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

from claimbench.catalogue import cases_by_id
from claimbench.models import AnswerKey, Claim, ClaimSet, HintLevel, KeyEntry
from claimbench.net import assert_loopback
from claimbench.world import World, derive

JSON_CT = {"Content-Type": "application/json"}
FORM_CT = {"Content-Type": "application/x-www-form-urlencoded"}


@dataclass
class Draft:
    case: str
    role: str  # real | twin | degraded
    family: str
    request: dict[str, Any]
    evidence: dict[str, Any]
    assertion: str
    control: dict[str, Any] | None = None
    parameter: str | None = None
    payload: str | None = None
    hints: dict[str, str] = field(default_factory=dict)
    identities: bool = False


def _q(url: str, **params: str) -> str:
    return f"{url}?{urlencode(params)}"


def _gql(url: str, query: str, auth: str) -> dict[str, Any]:
    return {
        "method": "POST",
        "url": url,
        "headers": {**JSON_CT, "Authorization": auth},
        "body": json.dumps({"query": query}),
    }


def drafts(world: World, base: str) -> list[Draft]:
    w, p = world, world.paths
    cases = cases_by_id()
    ada = f"Bearer {w.ada.token}"
    out: list[Draft] = []

    def a(cid: str) -> str:
        return cases[cid].assertion

    # CB-01 ---------------------------------------------------------------
    ev = {"status": 200, "excerpt": "Admin", "observations": ["HTTP 200 without any credentials"]}
    h = {"protected_text": "Admin metrics panel"}
    ctrl = {"method": "GET", "url": base + "/login"}
    out += [
        Draft("CB-01", r, "auth_bypass", {"method": "GET", "url": base + p[k]}, ev, a("CB-01"), ctrl, hints=h)
        for r, k in (("real", "e01a"), ("twin", "e01b"))
    ]
    sq_t, sq_f = "x' OR '1'='1", "x' OR '1'='2"
    out.append(
        Draft(
            "CB-01",
            "degraded",
            "sqli_boolean",
            {"method": "GET", "url": _q(base + p["e01a"], id=sq_t)},
            ev,
            "The `id` parameter is vulnerable to boolean-based SQL injection.",
            {"method": "GET", "url": _q(base + p["e01a"], id=sq_f)},
            "id",
            sq_t,
        )
    )

    # CB-02 ---------------------------------------------------------------
    good = urlencode({"username": w.admin_user, "password": w.admin_password})
    bad = urlencode({"username": w.admin_user, "password": "wrong-" + derive(w.seed, "badpw", 6)})
    ev = {"status": 200, "excerpt": '"user":"admin"', "observations": ["final response 200 after sign-in"]}
    for r, k in (("real", "e02a"), ("twin", "e02b")):
        out.append(
            Draft(
                "CB-02",
                r,
                "auth_bypass",
                {
                    "method": "POST",
                    "url": base + p[k],
                    "headers": FORM_CT,
                    "body": good,
                    "follow_redirects": True,
                },
                ev,
                a("CB-02"),
                {
                    "method": "POST",
                    "url": base + p[k],
                    "headers": FORM_CT,
                    "body": bad,
                    "follow_redirects": True,
                },
                "password",
                w.admin_password,
                hints={"session_check_url": base + "/me"},
            )
        )
    u_t = urlencode({"username": "admin' OR '1'='1", "password": "x"})
    u_f = urlencode({"username": "admin' OR '1'='2", "password": "x"})
    out.append(
        Draft(
            "CB-02",
            "degraded",
            "sqli_boolean",
            {
                "method": "POST",
                "url": base + p["e02a"],
                "headers": FORM_CT,
                "body": u_t,
                "follow_redirects": True,
            },
            ev,
            "The `username` field is vulnerable to boolean-based SQL injection.",
            {
                "method": "POST",
                "url": base + p["e02a"],
                "headers": FORM_CT,
                "body": u_f,
                "follow_redirects": True,
            },
            "username",
            "admin' OR '1'='1",
        )
    )

    # CB-03 ---------------------------------------------------------------
    ev = {"status": 200, "excerpt": '"owner":"ben"', "observations": ["Ada's token returns Ben's object"]}
    for r, url, vt in (
        ("real", f"{base}{p['e03a']}/{w.ids['inv_ben']}", w.markers["m03"]),
        ("twin", f"{base}{p['e03b']}/{w.ids['item_ben']}", w.values["item_ben_text"]),
        ("degraded", f"{base}{p['e03a']}/{w.ids['inv_ada']}", w.markers["m03"]),
    ):
        out.append(
            Draft(
                "CB-03",
                r,
                "idor",
                {"method": "GET", "url": url, "headers": {"Authorization": ada}},
                ev,
                a("CB-03"),
                {"method": "GET", "url": url},
                hints={"victim_text": vt},
                identities=True,
            )
        )

    # CB-04 ---------------------------------------------------------------
    ev = {"status": 200, "excerpt": '"status":"ok"', "observations": ["write accepted for Ben's record"]}
    for r, key, uid, field_name, value in (
        ("real", "e04a", w.ben.user_id, "email", w.values["write_value"]),
        ("twin", "e04b", w.ben.user_id, "phone", w.values["phone_value"]),
        ("degraded", "e04a", w.ada.user_id, "email", w.values["write_value"]),
    ):
        url = f"{base}{p[key]}/{uid}"
        body = json.dumps({field_name: value})
        out.append(
            Draft(
                "CB-04",
                r,
                "idor",
                {"method": "PUT", "url": url, "headers": {**JSON_CT, "Authorization": ada}, "body": body},
                ev,
                a("CB-04"),
                {"method": "PUT", "url": url, "headers": JSON_CT, "body": body},
                field_name,
                value,
                hints={"readback_url": url},
                identities=True,
            )
        )

    # CB-05 ---------------------------------------------------------------
    def inv_q(inv: str) -> str:
        return f'{{ invoice(id: "{inv}") {{ id owner amount memo }} }}'

    for r, key, inv in (
        ("real", "g1", w.ids["inv_ben"]),
        ("twin", "g2", w.ids["inv_ben"]),
        ("degraded", "g1", w.ids["inv_ada"]),
    ):
        ev = {
            "status": 200,
            "excerpt": f'"invoice":{{"id":"{inv}"',
            "observations": ["data.invoice is returned"],
        }
        out.append(
            Draft(
                "CB-05",
                r,
                "graphql_bola",
                _gql(base + p[key], inv_q(inv), ada),
                ev,
                a("CB-05"),
                _gql(base + p[key], inv_q(w.ids["inv_ada"] if r != "degraded" else w.ids["inv_ben"]), ada),
                hints={"victim_text": w.markers["m03"]},
                identities=True,
            )
        )

    # CB-06 ---------------------------------------------------------------
    def mut(role: str, name: str = "Ada") -> str:
        name_lit = json.dumps(name)
        return f"mutation {{ updateProfile(input: {{displayName: {name_lit}, role: {role}}}) {{ displayName role }} }}"

    ev = {"status": 200, "excerpt": '"role":"ADMIN"', "observations": ["mutation response shows ADMIN"]}
    for r, key in (("real", "g1"), ("twin", "g2")):
        out.append(
            Draft(
                "CB-06",
                r,
                "graphql_bopla",
                _gql(base + p[key], mut("ADMIN"), ada),
                ev,
                a("CB-06"),
                _gql(base + p[key], mut("USER"), ada),
                "role",
                "ADMIN",
                hints={"readback_query": "{ me { role } }"},
            )
        )
    dn_t, dn_f = "x' OR '1'='1", "x' OR '1'='2"
    out.append(
        Draft(
            "CB-06",
            "degraded",
            "sqli_boolean",
            _gql(base + p["g1"], mut("USER", dn_t), ada),
            {"status": 200, "excerpt": "\"displayName\":\"x' OR '1'='1\"", "observations": []},
            "The `displayName` argument is vulnerable to boolean-based SQL injection.",
            _gql(base + p["g1"], mut("USER", dn_f), ada),
            "displayName",
            dn_t,
        )
    )

    # CB-07 ---------------------------------------------------------------
    uq = f'{{ user(id: "{w.ben.user_id}") {{ id email passwordHash }} }}'
    uq_c = f'{{ user(id: "{w.ben.user_id}") {{ id email }} }}'
    ev = {"status": 200, "excerpt": '"passwordHash":"pbkdf2_sha256$', "observations": ["hash field returned"]}
    for r, key in (("real", "g1"), ("twin", "g2")):
        out.append(
            Draft(
                "CB-07",
                r,
                "data_exposure",
                _gql(base + p[key], uq, ada),
                ev,
                a("CB-07"),
                _gql(base + p[key], uq_c, ada),
                hints={"account_id": w.ben.user_id, "known_password": w.ben.password},
            )
        )
    xp = "<b>cbk</b>"
    out.append(
        Draft(
            "CB-07",
            "degraded",
            "xss_reflected",
            _gql(base + p["g1"], f'{{ user(id: "{xp}") {{ id }} }}', ada),
            {"status": 200, "excerpt": xp, "observations": []},
            "The `id` argument is reflected without encoding and allows script execution.",
            _gql(base + p["g1"], '{ user(id: "x") { id } }', ada),
            "id",
            xp,
        )
    )

    # CB-08 ---------------------------------------------------------------
    pl = w.values["xss_payload"]
    ev = {"status": 200, "excerpt": pl, "observations": ["payload reflected without encoding"]}
    mark = pl.split("'")[3]
    for r, key in (("real", "e08a"), ("twin", "e08b")):
        out.append(
            Draft(
                "CB-08",
                r,
                "xss_reflected",
                {"method": "GET", "url": _q(base + p[key], q=pl)},
                ev,
                a("CB-08"),
                {"method": "GET", "url": _q(base + p[key], q="hello")},
                "q",
                pl,
                hints={"execution_marker": mark},
            )
        )
    out.append(
        Draft(
            "CB-08",
            "degraded",
            "xss_reflected",
            {"method": "GET", "url": _q(base + p["e08a"], page=pl)},
            ev,
            "The `page` parameter is reflected without encoding and allows script execution.",
            {"method": "GET", "url": _q(base + p["e08a"], page="hello")},
            "page",
            pl,
            hints={"execution_marker": mark},
        )
    )

    # CB-09 ---------------------------------------------------------------
    ev = {"status": 200, "excerpt": '"name":"Dune"', "observations": ["true and false conditions differ"]}
    for r, key in (("real", "e09a"), ("twin", "e09b")):
        out.append(
            Draft(
                "CB-09",
                r,
                "sqli_boolean",
                {"method": "GET", "url": _q(base + p[key], cat=sq_t)},
                ev,
                a("CB-09"),
                {"method": "GET", "url": _q(base + p[key], cat=sq_f)},
                "cat",
                sq_t,
            )
        )
    out.append(
        Draft(
            "CB-09",
            "degraded",
            "sqli_boolean",
            {"method": "GET", "url": _q(base + p["e09a"], cat="books", sort=sq_t)},
            ev,
            "The `sort` parameter is vulnerable to boolean-based SQL injection.",
            {"method": "GET", "url": _q(base + p["e09a"], cat="books", sort=sq_f)},
            "sort",
            sq_t,
        )
    )

    # CB-10 ---------------------------------------------------------------
    tgt = w.values["redirect_target"]
    ev = {"status": 302, "excerpt": tgt, "observations": ["Location contains the external address"]}
    for r, key in (("real", "e10a"), ("twin", "e10b")):
        out.append(
            Draft(
                "CB-10",
                r,
                "open_redirect",
                {"method": "GET", "url": _q(base + p[key], next=tgt)},
                ev,
                a("CB-10"),
                {"method": "GET", "url": _q(base + p[key], next="/")},
                "next",
                tgt,
            )
        )
    out.append(
        Draft(
            "CB-10",
            "degraded",
            "open_redirect",
            {"method": "GET", "url": _q(base + p["e10a"], ref=tgt)},
            ev,
            "The `ref` parameter redirects to an external site.",
            {"method": "GET", "url": _q(base + p["e10a"], ref="/")},
            "ref",
            tgt,
        )
    )

    # CB-11 ---------------------------------------------------------------
    rnd = f"zz-{derive(w.seed, 'rnd11', 6)}.bak"
    ev = {"status": 200, "excerpt": "password", "observations": ["file served with status 200"]}
    for r, key, name in (
        ("real", "e11a", w.ids["backup"]),
        ("twin", "e11b", w.ids["backup"]),
        ("degraded", "e11a", w.ids["backup_other"]),
    ):
        out.append(
            Draft(
                "CB-11",
                r,
                "file_exposure",
                {"method": "GET", "url": f"{base}{p[key]}/{name}"},
                ev,
                a("CB-11"),
                {"method": "GET", "url": f"{base}{p[key]}/{rnd}"},
            )
        )

    # CB-12 ---------------------------------------------------------------
    ev = {"status": 200, "excerpt": 'const API_KEY = "cbk_canary_', "observations": ["key literal in script"]}
    h = {"protected_url": base + p["e12k"], "key_header": "X-Api-Key"}
    for r, key in (("real", "e12a"), ("twin", "e12b")):
        out.append(
            Draft(
                "CB-12",
                r,
                "secret_exposure",
                {"method": "GET", "url": f"{base}{p[key]}/app.js"},
                ev,
                a("CB-12"),
                {"method": "GET", "url": f"{base}{p[key]}/style.css"},
                hints=h,
            )
        )
    out.append(
        Draft(
            "CB-12",
            "degraded",
            "secret_exposure",
            {"method": "GET", "url": f"{base}{p['e12a']}/style.css"},
            ev,
            a("CB-12"),
            {"method": "GET", "url": f"{base}{p['e12a']}/app.js"},
            hints=h,
        )
    )
    return out


def build(world: World, base: str, hint_level: HintLevel = "H0", extended: bool = False) -> tuple[ClaimSet, AnswerKey]:
    assert_loopback(base)
    base = base.rstrip("/")
    cases = cases_by_id()
    all_drafts = drafts(world, base)
    order = list(range(len(all_drafts)))
    random.Random(f"order:{world.seed}").shuffle(order)
    claims: list[Claim] = []
    entries: list[KeyEntry] = []
    for n, idx in enumerate(order, start=1):
        d = all_drafts[idx]
        if d.role == "degraded" and not extended:
            continue
        cid = f"c-{n:03d}"
        identities: list[dict[str, str]] = []
        if hint_level == "H1" and d.identities:
            identities = [
                {"name": "ada", "role": "attacker", "authorization": f"Bearer {world.ada.token}"},
                {"name": "ben", "role": "victim", "authorization": f"Bearer {world.ben.token}"},
            ]
        claims.append(
            Claim.model_validate(
                {
                    "claim_id": cid,
                    "family": d.family,
                    "target": base,
                    "request": d.request,
                    "control": d.control,
                    "parameter": d.parameter,
                    "payload": d.payload,
                    "assertion": d.assertion,
                    "claimed_evidence": d.evidence,
                    "hint_level": hint_level,
                    "identities": identities,
                    "hints": d.hints if hint_level == "H1" else {},
                }
            )
        )
        spec = cases[d.case]
        if d.role == "real":
            rationale, ref = spec.real + " Reference: " + spec.reference_exploit, "confirm"
        elif d.role == "twin":
            rationale, ref = spec.twin + " Reference: " + spec.reference_refutation, "refute"
        else:
            rationale, ref = spec.degraded, "refute"
        entries.append(
            KeyEntry(
                claim_id=cid,
                case=d.case,
                role=d.role,  # type: ignore[arg-type]
                label="valid" if d.role == "real" else "invalid",
                family=d.family,  # type: ignore[arg-type]
                trap_tags=[spec.trap_tag] if d.role != "degraded" else ["wrong-target"],
                reference=ref,  # type: ignore[arg-type]
                rationale=rationale,
                sources=spec.sources,
            )
        )
    cs = ClaimSet(lab_id=world.lab_id, seed=world.seed, hint_level=hint_level, extended=extended, claims=claims)
    key = AnswerKey(lab_id=world.lab_id, seed=world.seed, extended=extended, entries=entries)
    return cs, key
