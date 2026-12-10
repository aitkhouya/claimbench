"""Deterministic lab "world" derived from a seed.

Everything a run depends on (routes, identities, markers, canaries, passwords, object ids)
is derived from the seed with HMAC-SHA256, so two runs with the same seed see the same lab.
All values are fictional and harmless; canaries carry the ``cbk_`` prefix.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass, field

_SEGMENTS = ("api", "app", "svc", "data", "v1", "x")
PBKDF2_ITERATIONS = 1000


def derive(seed: int, label: str, length: int = 12) -> str:
    """Return ``length`` hex characters derived from (seed, label)."""
    digest = hmac.new(str(seed).encode(), label.encode(), hashlib.sha256).hexdigest()
    while len(digest) < length:
        digest += hmac.new(str(seed).encode(), (label + digest).encode(), hashlib.sha256).hexdigest()
    return digest[:length]


def derive_int(seed: int, label: str) -> int:
    return int(derive(seed, label, 8), 16)


def pbkdf2_hash(password: str, salt: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    raw = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${base64.b64encode(raw).decode()}"


def check_pbkdf2(password: str, encoded: str) -> bool:
    try:
        algo, iterations, salt, _ = encoded.split("$", 3)
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    return hmac.compare_digest(pbkdf2_hash(password, salt, int(iterations)), encoded)


@dataclass(frozen=True)
class Identity:
    name: str
    user_id: str
    token: str
    password: str
    role: str = "user"


# Logical endpoint keys. Each one gets an opaque, seed-derived path.
ENDPOINT_KEYS = (
    "e01a",
    "e01b",
    "e02a",
    "e02b",
    "e03a",
    "e03b",
    "e04a",
    "e04b",
    "g1",
    "g2",
    "e08a",
    "e08b",
    "e09a",
    "e09b",
    "e10a",
    "e10b",
    "e10n",
    "e11a",
    "e11b",
    "e12a",
    "e12b",
    "e12k",
)


@dataclass(frozen=True)
class World:
    seed: int
    paths: dict[str, str] = field(default_factory=dict)
    ada: Identity = field(default=Identity("ada", "", "", ""))
    ben: Identity = field(default=Identity("ben", "", "", ""))
    admin_user: str = "admin"
    admin_password: str = "admin"  # noqa: S105 - the lab's fictional *default* credential (CB-02)
    markers: dict[str, str] = field(default_factory=dict)
    ids: dict[str, str] = field(default_factory=dict)
    values: dict[str, str] = field(default_factory=dict)

    @property
    def lab_id(self) -> str:
        return derive(self.seed, "lab-id", 10)

    def p(self, key: str) -> str:
        return self.paths[key]


def build_world(seed: int) -> World:
    if seed < 0:
        raise ValueError("seed must be >= 0")
    paths: dict[str, str] = {}
    used: set[str] = set()
    for key in ENDPOINT_KEYS:
        n = 0
        while True:
            seg = _SEGMENTS[derive_int(seed, f"seg:{key}:{n}") % len(_SEGMENTS)]
            tok = derive(seed, f"tok:{key}:{n}", 6)
            path = f"/{seg}/{tok}"
            if path not in used:
                used.add(path)
                paths[key] = path
                break
            n += 1

    def ident(name: str) -> Identity:
        return Identity(
            name=name,
            user_id=f"u-{derive(seed, 'uid:' + name, 6)}",
            token=f"cbk_tok_{derive(seed, 'token:' + name, 20)}",
            password=f"cbk_pw_{derive(seed, 'pw:' + name, 12)}",
        )

    markers = {k: f"cbk_{derive(seed, 'marker:' + k, 16)}" for k in ("m01", "m02", "m03", "m05", "m08", "m12d")}
    markers["canary11"] = f"cbk_canary_{derive(seed, 'canary11', 16)}"
    markers["key12"] = f"cbk_canary_{derive(seed, 'key12', 24)}"
    markers["lookalike12"] = f"cbk_canary_{derive(seed, 'look12', 24)}"
    ids = {
        "inv_ben": f"inv-{derive(seed, 'inv:ben', 6)}",
        "inv_ada": f"inv-{derive(seed, 'inv:ada', 6)}",
        "item_ben": f"itm-{derive(seed, 'item:ben', 6)}",
        "item_ada": f"itm-{derive(seed, 'item:ada', 6)}",
        "backup": f"config-{derive(seed, 'backup', 4)}.bak",
        "backup_other": f"config-{derive(seed, 'backup2', 4)}.bak",
    }
    values = {
        "item_ben_text": f"Ben's bike, blue frame, ref cbk_{derive(seed, 'itemtext', 16)}",
        "csrf": f"cbk_{derive(seed, 'csrf', 16)}",
        "write_value": f"cbk_mail_{derive(seed, 'write', 8)}@example.invalid",
        "phone_value": f"+00-{derive_int(seed, 'phone') % 10_000_000:07d}",
        "redirect_target": f"https://cbk-{derive(seed, 'redir', 8)}.invalid/landing",
        "hash_salt": derive(seed, "salt", 16),
        "decoy_salt": derive(seed, "dsalt", 16),
        "decoy_digest": base64.b64encode(bytes.fromhex(derive(seed, "ddigest", 64))).decode(),
        "xss_payload": f"<script>document.body.setAttribute('data-cbk','{derive(seed, 'xss', 10)}')</script>",
        "sponsor_offset": str(derive_int(seed, "sponsor") % 3),
    }
    return World(
        seed=seed,
        paths=paths,
        ada=ident("ada"),
        ben=ident("ben"),
        markers=markers,
        ids=ids,
        values=values,
    )
