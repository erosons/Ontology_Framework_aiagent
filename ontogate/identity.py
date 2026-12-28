"""Authentication: short-lived signed tokens for people and for agents acting on a task."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

AUDIENCE = "ontogate"
ISSUER = "ontogate-demo-issuer"


class AuthenticationError(Exception):
    """The caller could not be proven."""


@dataclass(frozen=True)
class Identity:
    kind: str
    person: str
    token_id: str
    agent: str | None = None
    task_id: str | None = None


class TokenIssuer:
    """A stand-in for a real identity provider. Replace it before any real use."""

    def __init__(self, key: Ed25519PrivateKey | None = None):
        self._key = key or Ed25519PrivateKey.generate()
        self.public_key = self._key.public_key()

    def _issue(self, claims: dict, ttl: timedelta) -> str:
        now = datetime.now(UTC)
        base = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + ttl,
            "jti": str(uuid.uuid4()),
        }
        return jwt.encode(base | claims, self._key, algorithm="EdDSA")

    def for_person(self, person: str, ttl: timedelta = timedelta(minutes=30)) -> str:
        return self._issue({"kind": "person", "sub": person}, ttl)

    def for_agent(
        self, person: str, agent: str, task_id: str, ttl: timedelta = timedelta(minutes=10)
    ) -> str:
        claims = {"kind": "agent", "sub": person, "act": {"sub": agent}, "task": task_id}
        return self._issue(claims, ttl)


class TokenVerifier:
    def __init__(self, public_key):
        self._key = public_key
        self._revoked: set[str] = set()

    def revoke(self, token_id: str) -> None:
        self._revoked.add(token_id)

    def verify(self, token: str, kind: str) -> Identity:
        try:
            claims = jwt.decode(
                token,
                self._key,
                algorithms=["EdDSA"],
                audience=AUDIENCE,
                issuer=ISSUER,
                options={"require": ["exp", "iat", "jti", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("The token is not valid.") from exc
        if claims.get("kind") != kind:
            raise AuthenticationError(f"This step needs a token for a {kind}.")
        if claims["jti"] in self._revoked:
            raise AuthenticationError("The token was revoked.")
        actor = claims.get("act")
        agent = actor.get("sub") if isinstance(actor, dict) else None
        if kind == "agent" and not (agent and claims.get("task")):
            raise AuthenticationError("The token does not name an agent and a task.")
        return Identity(kind, claims["sub"], claims["jti"], agent, claims.get("task"))
