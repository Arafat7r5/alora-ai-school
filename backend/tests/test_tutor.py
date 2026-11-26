import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.services import tutor
from app.schemas.tutor import TutorReply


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
