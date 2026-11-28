import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import Conversation, Message, User
from app.schemas.conversation import (
    ConversationDetail,
    ConversationResponse,
    MessageResponse,
    NewMessage,
    ReplyResponse,
)
from app.schemas.tutor import TutorReply
from app.services.tutor import InvalidTutorResponseError, TutorUnavailableError, answer_question, stream_answer


router = APIRouter(prefix="/conversations", tags=["conversations"])


def owned_conversation(db: Session, conversation_id: int, user_id: int) -> Conversation:
    conversation = db.scalar(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.owner_id == user_id)
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.get("", response_model=list[ConversationResponse])
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Conversation]:
    return list(db.scalars(select(Conversation).where(Conversation.owner_id == user.id).order_by(Conversation.id.desc())))


@router.post("", response_model=ConversationResponse, status_code=201)
def create_conversation(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Conversation:
    conversation = Conversation(owner_id=user.id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Conversation:
    return owned_conversation(db, conversation_id, user.id)


PROVIDER_ERROR = "The AI provider could not answer. Please try again."


def clean_question(data: NewMessage) -> str:
    question = data.content.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Message cannot be blank")
    return question


def recent_history(db: Session, conversation_id: int) -> list[Message]:
    history = list(db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id.desc()).limit(12)))
    history.reverse()
    return history


def save_exchange(db: Session, conversation: Conversation, question: str, reply: TutorReply) -> ReplyResponse:
    """Store the question and the validated reply together, so a failed reply saves neither."""
    user_message = Message(conversation_id=conversation.id, role="user", content=question)
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=f"{reply.answer}\n\n{reply.follow_up_question}",
        visualizations=[item.model_dump(mode="json") for item in reply.visualizations],
    )
    db.add_all([user_message, assistant_message])
    if conversation.title == "New conversation":
        conversation.title = question[:100]
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)
    return ReplyResponse(
        question=MessageResponse.model_validate(user_message),
        answer=MessageResponse.model_validate(assistant_message),
    )


@router.post("/{conversation_id}/messages", response_model=ReplyResponse, status_code=201)
def send_message(
    conversation_id: int,
    data: NewMessage,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReplyResponse:
    question = clean_question(data)
    conversation = owned_conversation(db, conversation_id, user.id)
    history = recent_history(db, conversation_id)
    try:
        reply = answer_question(history, question)
    except TutorUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InvalidTutorResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=PROVIDER_ERROR) from exc
    return save_exchange(db, conversation, question, reply)


def sse(event: str, data: dict) -> str:
    """Format one Server-Sent Event: an event name line, a JSON data line, then a blank line."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def reply_events(db: Session, conversation: Conversation, question: str, chunks: Iterator[str | TutorReply]) -> Iterator[str]:
    reply: TutorReply | None = None
    try:
        for item in chunks:
            if isinstance(item, TutorReply):
                reply = item
            else:
                yield sse("delta", {"text": item})
    except InvalidTutorResponseError as exc:
        yield sse("error", {"detail": str(exc)})
        return
    except Exception:
        yield sse("error", {"detail": PROVIDER_ERROR})
        return
    if reply is None:
        yield sse("error", {"detail": PROVIDER_ERROR})
        return
    saved = save_exchange(db, conversation, question, reply)
    yield sse("done", saved.model_dump(mode="json"))


@router.post("/{conversation_id}/messages/stream")
def stream_message(
    conversation_id: int,
    data: NewMessage,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream the answer as Server-Sent Events: many `delta` events, then `done` or `error`.

    Checks that can fail (blank message, wrong owner, missing API key) run before the stream
    starts, so they still return normal HTTP error codes. After the first byte is sent the
    status is already 200, so later failures are reported as an `error` event instead.
    """
    question = clean_question(data)
    conversation = owned_conversation(db, conversation_id, user.id)
    history = recent_history(db, conversation_id)
    try:
        chunks = stream_answer(history, question)
    except TutorUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return StreamingResponse(
        reply_events(db, conversation, question, chunks),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
