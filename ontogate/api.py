"""A small HTTP interface. Start it with `ontogate serve`.

People and agents use different tokens. An agent token cannot open tasks or approve anything.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .gateway import Gateway, NotAllowed
from .identity import AuthenticationError


class TaskIn(BaseModel):
    agent: str
    purpose: str
    projects: list[str] = Field(min_length=1)


class AnswerIn(BaseModel):
    approve: bool


class RequestIn(BaseModel):
    resource: str
    columns: list[str] = Field(min_length=1, max_length=100)
    action: str = "read"
    limit: int = Field(default=100, ge=1, le=1000)


def create_app(gate: Gateway, issue_agent: Callable[[str, str, str], str]) -> FastAPI:
    """`issue_agent(person, agent, task)` returns a token for the agent on that task."""
    app = FastAPI(title="OntoGate", version="0.1.0")
    bearer = HTTPBearer()

    def token(found: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> str:
        return found.credentials

    Token = Annotated[str, Depends(token)]

    def guarded(call, *args):
        try:
            return call(*args)
        except AuthenticationError as exc:
            raise HTTPException(401, str(exc)) from exc
        except NotAllowed as exc:
            raise HTTPException(403, str(exc)) from exc

    @app.post("/tasks", status_code=201)
    def open_task(body: TaskIn, who: Token):
        task = guarded(gate.open_task, who, body.agent, body.purpose, body.projects)
        return {
            "task": task.id,
            "expires_at": task.expires_at,
            "agent_token": issue_agent(task.person, task.agent, task.id),
        }

    @app.delete("/tasks/{task_id}", status_code=204)
    def close_task(task_id: str, who: Token):
        guarded(gate.close_task, who, task_id)

    @app.post("/approvals/{approval_id}", status_code=204)
    def answer(approval_id: str, body: AnswerIn, who: Token):
        guarded(gate.answer, who, approval_id, body.approve)

    @app.post("/requests")
    def request(body: RequestIn, who: Token):
        result = guarded(gate.request, who, body.resource, body.columns, body.action, body.limit)
        return {
            "effect": result.decision.effect,
            "code": result.decision.code,
            "reason": result.decision.reason,
            "approval": result.approval_id,
            "rows": result.rows,
        }

    return app
