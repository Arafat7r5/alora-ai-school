import json
import os
from contextlib import asynccontextmanager

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-with-at-least-thirty-two-characters")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app.api.routes import conversations
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.tutor import InvalidTutorResponseError
from app.schemas.tutor import TutorReply


def test_register_login_and_conversation_ownership(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, class_=Session)

    def test_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    monkeypatch.setattr(conversations, "answer_question", lambda history, question: TutorReply.model_validate({
        "answer": "A C variable stores a value.",
        "follow_up_question": "What value does x hold?",
        "visualizations": [
            {"type": "bar_chart", "title": "Build stages", "unit": "ms", "points": [{"label": "Compile", "value": 50}, {"label": "Link", "value": 30}]},
            {"type": "line_chart", "title": "Build time by run", "unit": "ms", "points": [{"label": "Run 1", "value": 90}, {"label": "Run 2", "value": 80}]},
            {"type": "table", "title": "Variable example", "columns": ["Expression", "Meaning"], "rows": [["x", "Stored value"]]},
        ],
    }))

    @asynccontextmanager
    async def no_lifespan(_app):
        yield

    monkeypatch.setattr(app.router, "lifespan_context", no_lifespan)

    try:
        with TestClient(app) as client:
            alice = client.post("/api/auth/register", json={"email": "alice@example.com", "password": "correct-horse-1"})
            assert alice.status_code == 201
            assert client.post("/api/auth/register", json={"email": "alice@example.com", "password": "correct-horse-1"}).status_code == 409
            assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-password"}).status_code == 401
            login = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "correct-horse-1"})
            assert login.status_code == 200
            alice_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            assert client.get("/api/conversations").status_code == 401
            created = client.post("/api/conversations", headers=alice_headers)
            assert created.status_code == 201
            conversation_id = created.json()["id"]
            reply = client.post(
                f"/api/conversations/{conversation_id}/messages",
                headers=alice_headers,
                json={"content": "What is a variable?"},
            )
            assert reply.status_code == 201
            assert reply.json()["answer"]["content"] == "A C variable stores a value.\n\nWhat value does x hold?"
            assert [visual["type"] for visual in reply.json()["answer"]["visualizations"]] == ["bar_chart", "line_chart", "table"]
            saved_messages = client.get(f"/api/conversations/{conversation_id}", headers=alice_headers).json()["messages"]
            assert len(saved_messages) == 2
            assert saved_messages[1]["visualizations"] == reply.json()["answer"]["visualizations"]

            def invalid_answer(_history, _question):
                raise InvalidTutorResponseError("The tutor returned an invalid answer. Please try again.")

            monkeypatch.setattr(conversations, "answer_question", invalid_answer)
            failed = client.post(
                f"/api/conversations/{conversation_id}/messages",
                headers=alice_headers,
                json={"content": "Explain pointers"},
            )
            assert failed.status_code == 502
            assert len(client.get(f"/api/conversations/{conversation_id}", headers=alice_headers).json()["messages"]) == 2

            bob = client.post("/api/auth/register", json={"email": "bob@example.com", "password": "correct-horse-2"})
            bob_headers = {"Authorization": f"Bearer {bob.json()['access_token']}"}
            assert client.get(f"/api/conversations/{conversation_id}", headers=bob_headers).status_code == 404
            assert client.post(f"/api/conversations/{conversation_id}/messages", headers=bob_headers, json={"content": "Hi"}).status_code == 404
            assert client.get("/api/conversations", headers=bob_headers).json() == []
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_streamed_reply_is_sent_in_pieces_and_saved(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, class_=Session)

    def test_db():
        with session_factory() as session:
            yield session

    @asynccontextmanager
    async def no_lifespan(_app):
        yield

    app.dependency_overrides[get_db] = test_db
    monkeypatch.setattr(app.router, "lifespan_context", no_lifespan)
    reply = TutorReply.model_validate({"answer": "A C variable stores a value.", "follow_up_question": "What value does x hold?", "visualizations": []})
    monkeypatch.setattr(conversations, "stream_answer", lambda history, question: iter(["A C variable ", "stores a value.", reply]))

    try:
        with TestClient(app) as client:
            token = client.post("/api/auth/register", json={"email": "carol@example.com", "password": "correct-horse-3"}).json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            conversation_id = client.post("/api/conversations", headers=headers).json()["id"]

            response = client.post(f"/api/conversations/{conversation_id}/messages/stream", headers=headers, json={"content": "What is a variable?"})
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            events = parse_sse(response.text)
            assert events[:2] == [("delta", {"text": "A C variable "}), ("delta", {"text": "stores a value."})]
            assert events[-1][0] == "done"
            assert events[-1][1]["answer"]["content"] == "A C variable stores a value.\n\nWhat value does x hold?"
            assert len(client.get(f"/api/conversations/{conversation_id}", headers=headers).json()["messages"]) == 2

            def broken_stream(_history, _question):
                yield "Partial text"
                raise InvalidTutorResponseError("The tutor returned an invalid answer. Please try again.")

            monkeypatch.setattr(conversations, "stream_answer", broken_stream)
            failed = client.post(f"/api/conversations/{conversation_id}/messages/stream", headers=headers, json={"content": "Explain pointers"})
            assert parse_sse(failed.text)[-1] == ("error", {"detail": "The tutor returned an invalid answer. Please try again."})
            assert len(client.get(f"/api/conversations/{conversation_id}", headers=headers).json()["messages"]) == 2

            assert client.post(f"/api/conversations/{conversation_id}/messages/stream", headers=headers, json={"content": "   "}).status_code == 422
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
