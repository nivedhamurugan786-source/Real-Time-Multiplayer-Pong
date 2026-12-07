from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.game.models import GameStatus, PaddleSide


class RoomJoinResponse(BaseModel):
    room_code: str
    player_id: str
    session_id: str
    side: PaddleSide
    status: GameStatus
    waiting: bool


class ClientMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: str


class JoinMessage(ClientMessage):
    type: Literal["join"]
    player_id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=256)


class PaddleMoveMessage(ClientMessage):
    type: Literal["paddle_move"]
    direction: Literal[-1, 0, 1]


class RematchMessage(ClientMessage):
    type: Literal["rematch"]


class PingMessage(ClientMessage):
    type: Literal["ping"]


IncomingMessage = Annotated[
    Union[JoinMessage, PaddleMoveMessage, RematchMessage, PingMessage],
    Field(discriminator="type"),
]

incoming_message_adapter = TypeAdapter(IncomingMessage)

