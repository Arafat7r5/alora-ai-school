from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.tutor import Visualization


class ConversationResponse(BaseModel):
    id: int
    title: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    visualizations: list[Visualization] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(ConversationResponse):
    messages: list[MessageResponse]


class NewMessage(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ReplyResponse(BaseModel):
    question: MessageResponse
    answer: MessageResponse
