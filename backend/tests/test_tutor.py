import json
import os
from types import SimpleNamespace

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import tutor
from app.schemas.tutor import TutorReply


def stub_streaming_model(monkeypatch, reply_json: str):
    # GenericFakeChatModel streams its message back a few characters at a time, like a real model.
    fake = GenericFakeChatModel(messages=iter([AIMessage(content=reply_json)]))
    monkeypatch.setattr(tutor, "build_model", lambda: fake)


def test_stream_answer_yields_answer_pieces_then_validated_reply(monkeypatch):
    stub_streaming_model(monkeypatch, json.dumps({
        "answer": "A pointer stores the address of another variable.",
        "follow_up_question": "What does *p read?",
        "visualizations": [],
    }))

    items = list(tutor.stream_answer([], "What is a pointer?"))
    pieces, reply = items[:-1], items[-1]

    assert len(pieces) > 1, "the answer should arrive in several pieces"
    assert all(isinstance(piece, str) for piece in pieces)
    assert "".join(pieces) == "A pointer stores the address of another variable."
    assert isinstance(reply, TutorReply)
    assert reply.follow_up_question == "What does *p read?"


def test_stream_answer_rejects_invalid_reply_after_streaming(monkeypatch):
    stub_streaming_model(monkeypatch, json.dumps({"answer": "Pointers hold addresses.", "follow_up_question": "No question mark", "visualizations": []}))

    with pytest.raises(tutor.InvalidTutorResponseError):
        list(tutor.stream_answer([], "What is a pointer?"))


def test_stream_answer_needs_api_key_before_streaming(monkeypatch):
    monkeypatch.setattr(tutor, "get_settings", lambda: SimpleNamespace(openai_api_key="", openai_model="gpt-4.1-mini"))

    with pytest.raises(tutor.TutorUnavailableError):
        tutor.stream_answer([], "What is a pointer?")


def stub_model(monkeypatch, result):
    calls = {}

    class StructuredModel:
        def invoke(self, messages, config):
            calls["messages"] = messages
            calls["config"] = config
            return result

    class ChatModel:
        def __init__(self, **kwargs):
            calls["model_options"] = kwargs

        def with_structured_output(self, schema, method):
            calls["schema"] = schema
            calls["method"] = method
            return StructuredModel()

    monkeypatch.setattr(tutor, "get_settings", lambda: SimpleNamespace(openai_api_key="test-key", openai_model="gpt-4.1-mini"))
    monkeypatch.setattr(tutor, "ChatOpenAI", ChatModel)
    return calls


def test_tutor_validates_and_formats_structured_reply(monkeypatch):
    calls = stub_model(
        monkeypatch,
        {"answer": "  A pointer stores an address.  ", "follow_up_question": "  What does *p read?  ", "visualizations": []},
    )

    reply = tutor.answer_question([], "What is a pointer?")
    assert reply.answer == "A pointer stores an address."
    assert reply.follow_up_question == "What does *p read?"
    assert reply.visualizations == []
    assert calls["schema"] is TutorReply
    assert calls["method"] == "json_schema"
    assert calls["config"] == {"run_name": "c_tutor_reply", "tags": ["c-tutor"]}
    assert calls["messages"][-1].content == "What is a pointer?"


def test_tutor_accepts_all_three_visualization_shapes(monkeypatch):
    visuals = [
        {"type": "bar_chart", "title": "Build stages", "unit": "ms", "points": [{"label": "Compile", "value": 50}, {"label": "Link", "value": 30}]},
        {"type": "line_chart", "title": "Build time by run", "unit": "ms", "points": [{"label": "Run 1", "value": 90}, {"label": "Run 2", "value": 80}]},
        {"type": "table", "title": "C operators", "columns": ["Expression", "Meaning"], "rows": [["&x", "Address of x"], ["*p", "Value at p"]]},
    ]
    stub_model(monkeypatch, {"answer": "Here is the supplied data.", "follow_up_question": "What changed?", "visualizations": visuals})

    reply = tutor.answer_question([], "Compare these values")

    assert [item.type for item in reply.visualizations] == ["bar_chart", "line_chart", "table"]
    assert reply.visualizations[0].points[0].value == 50


@pytest.mark.parametrize(
    "reply",
    [
        {"answer": "   ", "follow_up_question": "What is a pointer?", "visualizations": []},
        {"answer": "A pointer stores an address.", "follow_up_question": "   ", "visualizations": []},
        {"answer": "A pointer stores an address.", "follow_up_question": "Try a pointer", "visualizations": []},
        {"answer": "A pointer stores an address.", "follow_up_question": "What is *p?"},
        {"answer": "A pointer stores an address.", "follow_up_question": "What is *p?", "visualizations": [], "extra": "unexpected"},
        {"answer": "A pointer stores an address.", "follow_up_question": "What is *p?", "visualizations": [{"type": "bar_chart", "title": "Bad", "unit": "ms", "points": [{"label": "Compile", "value": -1}]}]},
        {"answer": "A pointer stores an address.", "follow_up_question": "What is *p?", "visualizations": [{"type": "line_chart", "title": "Bad", "unit": "ms", "points": [{"label": "Only run", "value": 1}]}]},
        {"answer": "A pointer stores an address.", "follow_up_question": "What is *p?", "visualizations": [{"type": "table", "title": "Bad", "columns": ["A", "B"], "rows": [["only one cell"]]}]},
    ],
)
def test_tutor_rejects_invalid_model_replies(monkeypatch, reply):
    stub_model(monkeypatch, reply)

    with pytest.raises(tutor.InvalidTutorResponseError):
        tutor.answer_question([], "What is a pointer?")
