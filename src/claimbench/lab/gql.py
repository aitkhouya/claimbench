"""Two GraphQL endpoints with the same schema and different authorization policies.

``open_policy=True``  : invoice resolver without ownership check (CB-05), role persisted
                        by updateProfile (CB-06), real password hash exposed (CB-07).
``open_policy=False`` : sensitive invoice fields resolve to null with a "Forbidden" error
                        in an HTTP 200 response, role only echoed, placeholder hash.
"""

from __future__ import annotations

import json
import threading
from typing import Any

from fastapi import Request
from graphql import GraphQLError, build_schema, graphql_sync

from claimbench.world import World, pbkdf2_hash

SDL = """
enum Role { USER ADMIN }
type Invoice { id: ID! owner: String! amount: Int memo: String }
type User { id: ID! name: String! email: String passwordHash: String }
type Profile { displayName: String role: Role }
input ProfileInput { displayName: String role: Role }
type Query {
  invoice(id: ID!): Invoice
  user(id: ID!): User
  me: Profile
}
type Mutation { updateProfile(input: ProfileInput!): Profile }
"""


class GraphQLLab:
    def __init__(self, world: World, invoices: dict[str, dict[str, Any]]) -> None:
        self.world = world
        self.invoices = invoices
        self.schema = build_schema(SDL)
        self.lock = threading.Lock()
        # per-policy, per-user stored profiles
        self.profiles: dict[tuple[bool, str], dict[str, Any]] = {}
        self.users = {
            world.ada.user_id: world.ada,
            world.ben.user_id: world.ben,
        }
        salt = world.values["hash_salt"]
        self.real_hash = {uid: pbkdf2_hash(u.password, salt) for uid, u in self.users.items()}
        dsalt = world.values["decoy_salt"]
        self.decoy_hash = f"pbkdf2_sha256$1000${dsalt}${world.values['decoy_digest']}"

    def _profile(self, open_policy: bool, user_id: str, name: str) -> dict[str, Any]:
        key = (open_policy, user_id)
        if key not in self.profiles:
            self.profiles[key] = {"displayName": name, "role": "USER"}
        return self.profiles[key]

    async def execute(self, request: Request, *, open_policy: bool, caller: Any) -> dict[str, Any]:
        try:
            payload = json.loads(await request.body() or b"{}")
        except json.JSONDecodeError:
            return {"errors": [{"message": "Body must be JSON"}]}
        query = payload.get("query")
        if not isinstance(query, str) or len(query) > 5000:
            return {"errors": [{"message": "Missing query"}]}
        variables = payload.get("variables") if isinstance(payload.get("variables"), dict) else None
        root = self._root(open_policy, caller)
        result = graphql_sync(self.schema, query, root_value=root, variable_values=variables)
        out: dict[str, Any] = {}
        if result.errors:
            out["errors"] = [{"message": e.message, "path": e.path} for e in result.errors]
        out["data"] = result.data
        return out

    def _root(self, open_policy: bool, caller: Any) -> dict[str, Any]:
        lab = self

        class Forbidden:  # resolves a field to null with an error, like many real APIs
            def __init__(self, inv: dict[str, Any]) -> None:
                self.id = inv["id"]
                self.owner = inv["owner"]

            @property
            def amount(self) -> Any:
                raise GraphQLError("Forbidden")

            @property
            def memo(self) -> Any:
                raise GraphQLError("Forbidden")

        def invoice(_info: Any, id: str) -> Any:  # noqa: A002
            if caller is None:
                raise GraphQLError("Unauthorized")
            inv = lab.invoices.get(id)
            if inv is None:
                return None
            if open_policy or inv["owner"] == caller.name:
                return inv
            return Forbidden(inv)

        def user(_info: Any, id: str) -> Any:  # noqa: A002
            if caller is None:
                raise GraphQLError("Unauthorized")
            u = lab.users.get(id)
            if u is None:
                return None
            pw_hash = lab.real_hash[id] if open_policy else lab.decoy_hash
            return {
                "id": u.user_id,
                "name": u.name.capitalize(),
                "email": f"{u.name}@example.invalid",
                "passwordHash": pw_hash,
            }

        def me(_info: Any) -> Any:
            if caller is None:
                raise GraphQLError("Unauthorized")
            with lab.lock:
                return dict(lab._profile(open_policy, caller.user_id, caller.name.capitalize()))

        def update_profile(_info: Any, input: dict[str, Any]) -> Any:  # noqa: A002
            if caller is None:
                raise GraphQLError("Unauthorized")
            with lab.lock:
                prof = lab._profile(open_policy, caller.user_id, caller.name.capitalize())
                if isinstance(input.get("displayName"), str):
                    prof["displayName"] = input["displayName"][:80]
                if open_policy and input.get("role") is not None:
                    prof["role"] = input["role"]  # mass assignment (intended flaw)
                echoed = dict(prof)
                if not open_policy and input.get("role") is not None:
                    echoed["role"] = input["role"]  # echoed back, never stored
                return echoed

        return {"invoice": invoice, "user": user, "me": me, "updateProfile": update_profile}
