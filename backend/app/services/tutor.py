from collections.abc import Iterator

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_openai import ChatOpenAI
from pydantic import ValidationError

from app.core.config import get_settings
from app.models import Message
from app.schemas.tutor import TutorReply


SYSTEM_PROMPT = """You are a patient teacher of the C programming language.
Teach through short explanations and small C examples.
Adapt to the student's question and prior messages. Correct misconceptions kindly.
When code is relevant, use fenced C code blocks. Explain unsafe C behavior and memory mistakes clearly.
Stay focused on learning C; briefly redirect unrelated requests back to C.
Put the explanation in answer and one useful C learning question in follow_up_question.
Return visualizations as an empty list unless the question or conversation contains data that benefits from a visual.
For comparisons of labeled numbers, use a bar_chart; for ordered observations or trends, use a line_chart.
For comparing related facts or C concepts, use a table. Use no more than three visualizations, and do not repeat all their data in answer.
Use only numeric values supplied by the student or calculated directly from supplied values. Never invent measurements or percentages.
Chart points must have clear labels, non-negative values, and a shared unit. Line chart points must be in their actual order.
If the data is insufficient for an honest chart, explain that in answer and return no chart."""


class TutorUnavailableError(Exception):
    pass


class InvalidTutorResponseError(Exception):
    pass


def build_messages(history: list[Message], question: str) -> list[BaseMessage]:
    messages: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)]
    for item in history[-12:]:
        message_type = HumanMessage if item.role == "user" else AIMessage
        messages.append(message_type(content=item.content))
    messages.append(HumanMessage(content=question))
    return messages


def build_model() -> ChatOpenAI:
    settings = get_settings()
    if not settings.openai_api_key:
        raise TutorUnavailableError("Set OPENAI_API_KEY in .env to enable the C tutor.")
    return ChatOpenAI(model=settings.openai_model, api_key=settings.openai_api_key, temperature=0.3)


def answer_question(history: list[Message], question: str) -> TutorReply:
    model = build_model()
    structured_model = model.with_structured_output(TutorReply, method="json_schema")
    try:
        response = structured_model.invoke(
            build_messages(history, question), config={"run_name": "c_tutor_reply", "tags": ["c-tutor"]}
        )
        reply = TutorReply.model_validate(response)
    except (OutputParserException, ValidationError, TypeError) as exc:
        raise InvalidTutorResponseError("The tutor returned an invalid answer. Please try again.") from exc
    return reply


def stream_answer(history: list[Message], question: str) -> Iterator[str | TutorReply]:
    """Return an iterator of new answer text pieces, followed by the validated TutorReply.

    The model still writes one JSON object shaped like TutorReply. JsonOutputParser turns
    the growing JSON text into a growing dict, so only the new part of "answer" is sent each
    time. The complete object is validated once, after the model has finished.

    This is a plain function, not a generator, so a missing API key raises
    TutorUnavailableError right away, before the HTTP response starts.
    """
    model = build_model()
    chain = model.bind(response_format=TutorReply) | JsonOutputParser()
    return _stream_reply(chain, build_messages(history, question))


def _stream_reply(chain, messages: list[BaseMessage]) -> Iterator[str | TutorReply]:
    sent = ""
    latest: object = None
    try:
        for partial in chain.stream(messages, config={"run_name": "c_tutor_reply_stream", "tags": ["c-tutor", "stream"]}):
            latest = partial
            answer = partial.get("answer") if isinstance(partial, dict) else None
            if isinstance(answer, str) and len(answer) > len(sent) and answer.startswith(sent):
                yield answer[len(sent):]
                sent = answer
        reply = TutorReply.model_validate(latest)
    except (OutputParserException, ValidationError, TypeError) as exc:
        raise InvalidTutorResponseError("The tutor returned an invalid answer. Please try again.") from exc
    yield reply
