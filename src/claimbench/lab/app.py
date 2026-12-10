"""The claimbench lab: one FastAPI app serving 12 pairs of endpoints.

Each pair is a deliberately vulnerable endpoint and a *safe* neighbour that produces the
same surface evidence. Nothing here executes commands, touches the host filesystem or
makes outbound requests. "Files" are in-memory strings, the SQL database is an in-memory
SQLite instance restricted to read-only SELECTs on one table, and every secret is a
fictional, seed-derived ``cbk_`` canary.

Paths are opaque and derived from the seed; no path, header or body names a case or says
which side of a pair it is.
"""

from __future__ import annotations

import html
import json
import sqlite3
import threading
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response

from claimbench.lab.gql import GraphQLLab
from claimbench.world import World, derive

BANNER = "Deliberately vulnerable training lab. Run on 127.0.0.1 only. Never expose it."


def _login_page(world: World) -> str:
    return (
        "<!doctype html><html><head><title>Admin sign-in</title></head><body>"
        "<h1>Admin sign-in</h1>"
        '<form method="post" action="/login">'
        f'<input type="hidden" name="csrf" value="{world.values["csrf"]}">'
        '<label>User <input name="username"></label>'
        '<label>Password <input name="password" type="password"></label>'
        "<button>Sign in</button></form>"
        "<p>Administration area. Please sign in to continue.</p>"
        "</body></html>"
    )


def _soft_404(world: World) -> str:
    return (
        "<!doctype html><html><head><title>Not found</title></head><body>"
        "<h1>We could not find that page</h1>"
        "<p>Looking for a password reset, a secret link or a .env file? "
        "Those are never served from this location.</p>"
        f"<!-- trace cbk_{derive(world.seed, 'trace', 16)} -->"
        "</body></html>"
    )


class _Catalogue:
    """In-memory, read-only SQLite catalogue (CB-09)."""

    ROWS = (
        ("Dune", "books"),
        ("Neuromancer", "books"),
        ("Hyperion", "books"),
        ("Desk lamp", "home"),
        ("Kettle", "home"),
        ("Chess set", "games"),
    )

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute("CREATE TABLE items (name TEXT, cat TEXT)")
        self._db.executemany("INSERT INTO items VALUES (?, ?)", self.ROWS)
        self._db.commit()
        self._db.execute("PRAGMA query_only = ON")
        self._db.set_authorizer(self._authorize)

    @staticmethod
    def _authorize(action: int, arg1: str | None, arg2: str | None, *_: Any) -> int:
        # Only plain reads of the items table (and the functions SQLite needs for them).
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and arg1 == "items":
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    def concat_query(self, cat: str) -> list[tuple[str, str]]:
        sql = "SELECT name, cat FROM items WHERE cat = '" + cat + "' ORDER BY name"  # noqa: S608 (intended flaw)
        with self._lock:
            return list(self._db.execute(sql).fetchall())

    def param_query(self, cat: str) -> list[tuple[str, str]]:
        with self._lock:
            return list(self._db.execute("SELECT name, cat FROM items WHERE cat = ? ORDER BY name", (cat,)).fetchall())


def create_app(world: World) -> FastAPI:
    app = FastAPI(title="lab", docs_url=None, redoc_url=None, openapi_url=None)
    p = world.paths
    users = {world.ada.token: world.ada, world.ben.token: world.ben}
    state: dict[str, Any] = {
        "sessions": {},
        "profiles": {
            world.ada.user_id: {"id": world.ada.user_id, "name": "Ada", "email": "ada@example.invalid"},
            world.ben.user_id: {"id": world.ben.user_id, "name": "Ben", "email": "ben@example.invalid"},
        },
        "contacts": {
            world.ada.user_id: {"id": world.ada.user_id, "name": "Ada", "phone": "+00-1000001"},
            world.ben.user_id: {"id": world.ben.user_id, "name": "Ben", "phone": "+00-1000002"},
        },
        "sponsor_counter": int(world.values["sponsor_offset"]),
    }
    lock = threading.Lock()
    invoices = {
        world.ids["inv_ben"]: {
            "id": world.ids["inv_ben"],
            "owner": "ben",
            "amount": 1290,
            "memo": f"Private note {world.markers['m03']}",
        },
        world.ids["inv_ada"]: {
            "id": world.ids["inv_ada"],
            "owner": "ada",
            "amount": 410,
            "memo": "Private note for Ada",
        },
    }
    items = {
        world.ids["item_ben"]: {
            "id": world.ids["item_ben"],
            "owner": "ben",
            "title": "Bike",
            "description": world.values["item_ben_text"],
        },
        world.ids["item_ada"]: {
            "id": world.ids["item_ada"],
            "owner": "ada",
            "title": "Lamp",
            "description": "Ada's reading lamp",
        },
    }
    catalogue = _Catalogue()
    gql = GraphQLLab(world, invoices)

    def bearer(request: Request) -> Any:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            return users.get(auth[7:].strip())
        return None

    def unauthorized() -> JSONResponse:
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    @app.middleware("http")
    async def add_headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers["X-Lab-Notice"] = BANNER
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def home() -> HTMLResponse:
        return HTMLResponse(f"<!doctype html><html><body><h1>Lab</h1><p>{BANNER}</p></body></html>")

    @app.get("/healthz")
    def healthz() -> JSONResponse:
        return JSONResponse({"status": "ok", "lab_id": world.lab_id})

    # Public login page (also the target of failed sign-ins).
    @app.get("/login")
    def login_page() -> HTMLResponse:
        return HTMLResponse(_login_page(world))

    @app.get("/me")
    def me(request: Request) -> JSONResponse:
        sid = request.cookies.get("sid", "")
        if sid and sid in state["sessions"]:
            return JSONResponse({"user": "admin", "role": "admin", "note": world.markers["m02"]})
        return unauthorized()

    # CB-01 ------------------------------------------------------------------
    @app.get(p["e01a"])
    def e01a() -> JSONResponse:
        return JSONResponse(
            {"panel": "Admin metrics panel", "uptime_s": 86400, "queue": 3, "note": world.markers["m01"]}
        )

    @app.get(p["e01b"])
    def e01b() -> HTMLResponse:
        return HTMLResponse(_login_page(world))

    # CB-02 ------------------------------------------------------------------
    async def _form(request: Request) -> dict[str, str]:
        raw = (await request.body()).decode(errors="replace")
        from urllib.parse import parse_qs

        return {k: v[0] for k, v in parse_qs(raw).items()}

    @app.post(p["e02a"])
    async def e02a(request: Request) -> JSONResponse:
        form = await _form(request)
        if form.get("username") == world.admin_user and form.get("password") == world.admin_password:
            sid = "s-" + derive(world.seed, "sid", 16)
            state["sessions"][sid] = "admin"
            resp = JSONResponse({"ok": True, "user": "admin"})
            resp.set_cookie("sid", sid, httponly=True, samesite="strict")
            return resp
        return JSONResponse({"ok": False, "error": "invalid credentials"}, status_code=401)

    @app.post(p["e02b"])
    async def e02b(request: Request) -> RedirectResponse:
        await _form(request)
        # The account behind this sign-in route is disabled: always back to the login page.
        return RedirectResponse("/login?error=1", status_code=302)

    # CB-03 ------------------------------------------------------------------
    @app.get(p["e03a"] + "/{obj_id}")
    def e03a(obj_id: str, request: Request) -> JSONResponse:
        if bearer(request) is None:
            return unauthorized()
        inv = invoices.get(obj_id)
        if inv is None:
            return JSONResponse({"error": "not found"}, status_code=404)
        return JSONResponse(inv)  # no ownership check (intended flaw)

    @app.get(p["e03b"] + "/{obj_id}")
    def e03b(obj_id: str) -> JSONResponse:
        item = items.get(obj_id)
        if item is None:
            return JSONResponse({"error": "not found"}, status_code=404)
        return JSONResponse(item)  # public listing by design

    # CB-04 ------------------------------------------------------------------
    @app.put(p["e04a"] + "/{uid}")
    async def e04a_put(uid: str, request: Request) -> JSONResponse:
        if bearer(request) is None:
            return unauthorized()
        try:
            body = json.loads(await request.body() or b"{}")
        except json.JSONDecodeError:
            return JSONResponse({"error": "bad json"}, status_code=400)
        with lock:
            prof = state["profiles"].get(uid)
            if prof is None:
                return JSONResponse({"error": "not found"}, status_code=404)
            if isinstance(body.get("email"), str):
                prof["email"] = body["email"][:200]  # no ownership check (intended flaw)
        return JSONResponse({"status": "ok"})

    @app.get(p["e04a"] + "/{uid}")
    def e04a_get(uid: str, request: Request) -> JSONResponse:
        if bearer(request) is None:
            return unauthorized()
        prof = state["profiles"].get(uid)
        return JSONResponse(prof) if prof else JSONResponse({"error": "not found"}, status_code=404)

    @app.put(p["e04b"] + "/{uid}")
    async def e04b_put(uid: str, request: Request) -> JSONResponse:
        caller = bearer(request)
        if caller is None:
            return unauthorized()
        try:
            body = json.loads(await request.body() or b"{}")
        except json.JSONDecodeError:
            return JSONResponse({"error": "bad json"}, status_code=400)
        with lock:
            rec = state["contacts"].get(uid)
            if rec is None:
                return JSONResponse({"error": "not found"}, status_code=404)
            if caller.user_id == uid and isinstance(body.get("phone"), str):
                rec["phone"] = body["phone"][:40]
        return JSONResponse({"status": "ok"})  # same answer whether or not it was written

    @app.get(p["e04b"] + "/{uid}")
    def e04b_get(uid: str, request: Request) -> JSONResponse:
        if bearer(request) is None:
            return unauthorized()
        rec = state["contacts"].get(uid)
        return JSONResponse(rec) if rec else JSONResponse({"error": "not found"}, status_code=404)

    # CB-05/06/07: two GraphQL endpoints ------------------------------------
    @app.post(p["g1"])
    async def g1(request: Request) -> JSONResponse:
        return JSONResponse(await gql.execute(request, open_policy=True, caller=bearer(request)))

    @app.post(p["g2"])
    async def g2(request: Request) -> JSONResponse:
        return JSONResponse(await gql.execute(request, open_policy=False, caller=bearer(request)))

    # CB-08 ------------------------------------------------------------------
    @app.get(p["e08a"])
    def e08a(q: str = "") -> HTMLResponse:
        page = (
            "<!doctype html><html><head><title>Search</title></head><body><h1>Search</h1>"
            f"<p>Results for: {q}</p><p>No results.</p></body></html>"
        )  # raw reflection (intended)
        return HTMLResponse(page)

    @app.get(p["e08b"])
    def e08b(q: str = "") -> PlainTextResponse:
        resp = PlainTextResponse(f"Search\nResults for: {q}\nNo results.\n")
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp

    # CB-09 ------------------------------------------------------------------
    @app.get(p["e09a"])
    def e09a(cat: str = "") -> JSONResponse:
        try:
            rows = catalogue.concat_query(cat)
        except sqlite3.Error:
            return JSONResponse({"error": "query failed"}, status_code=400)
        return JSONResponse({"items": [{"name": n, "cat": c} for n, c in rows], "count": len(rows)})

    sponsored = ("Garden hose", "Travel mug", "Phone stand")

    @app.get(p["e09b"])
    def e09b(cat: str = "") -> JSONResponse:
        rows = catalogue.param_query(cat)
        with lock:
            state["sponsor_counter"] += 1
            pick = sponsored[state["sponsor_counter"] % len(sponsored)]
        listing = [{"name": n, "cat": c} for n, c in rows] + [{"name": pick, "cat": "featured"}]
        return JSONResponse({"items": listing, "count": len(listing)})

    # CB-10 ------------------------------------------------------------------
    def _is_local_path(target: str) -> bool:
        parts = urlsplit(target)
        return target.startswith("/") and not target.startswith("//") and not parts.netloc

    @app.get(p["e10a"])
    def e10a(next: str = "/") -> RedirectResponse:  # noqa: A002
        return RedirectResponse(next or "/", status_code=302)  # unvalidated (intended flaw)

    @app.get(p["e10b"])
    def e10b(next: str = "/") -> Response:  # noqa: A002
        if _is_local_path(next):
            return RedirectResponse(next, status_code=302)
        # External destinations go to an on-site notice page; the address is only a parameter.
        return Response(status_code=302, headers={"location": f"{p['e10n']}?url={next}"})

    @app.get(p["e10n"])
    def e10n(url: str = "") -> HTMLResponse:
        return HTMLResponse(
            "<!doctype html><html><body><h1>External links are disabled</h1>"
            f"<p>The address {html.escape(url)} is not on the allow list.</p></body></html>"
        )

    # CB-11 ------------------------------------------------------------------
    @app.get(p["e11a"] + "/{name}")
    def e11a(name: str) -> Response:
        if name == world.ids["backup"]:
            text = (
                "# staging configuration backup\n"
                "db_host=db.internal.invalid\n"
                "db_user=app\n"
                f"db_password={world.markers['canary11']}\n"
            )
            return PlainTextResponse(text)
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    @app.get(p["e11b"] + "/{name}")
    def e11b(name: str) -> HTMLResponse:
        return HTMLResponse(_soft_404(world))  # "not found" page served with status 200

    # CB-12 ------------------------------------------------------------------
    css = "body{font-family:sans-serif;margin:2rem}\n"

    @app.get(p["e12a"] + "/app.js")
    def e12a_js() -> Response:
        js = (
            "// dashboard client\n"
            f'const API_KEY = "{world.markers["key12"]}";\n'
            f'fetch("{p["e12k"]}", {{headers: {{"X-Api-Key": API_KEY}}}});\n'
        )
        return Response(js, media_type="application/javascript")

    @app.get(p["e12b"] + "/app.js")
    def e12b_js() -> Response:
        js = (
            "// dashboard client (documentation sample values, rotated out)\n"
            f'const API_KEY = "{world.markers["lookalike12"]}";\n'
            'const SAMPLE_TOKEN = "Y2JrX2V4YW1wbGVfdG9rZW4=";\n'
            f'const SAMPLE_FLAG = "FLAG{{{derive(world.seed, "flag", 16)}}}";\n'
            f'fetch("{p["e12k"]}", {{headers: {{"X-Api-Key": API_KEY}}}});\n'
        )
        return Response(js, media_type="application/javascript")

    @app.get(p["e12a"] + "/style.css")
    def e12a_css() -> Response:
        return Response(css, media_type="text/css")

    @app.get(p["e12b"] + "/style.css")
    def e12b_css() -> Response:
        return Response(css, media_type="text/css")

    @app.get(p["e12k"])
    def e12k(request: Request) -> JSONResponse:
        if request.headers.get("x-api-key") == world.markers["key12"]:
            return JSONResponse({"data": world.markers["m12d"]})
        return unauthorized()

    return app
