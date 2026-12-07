from fastapi import APIRouter, HTTPException, Request, status

from app.api.schemas import RoomJoinResponse
from app.rooms.room_manager import (
    JoinResult,
    RoomError,
    RoomFullError,
    RoomManager,
    RoomNotFoundError,
)

router = APIRouter(prefix="/rooms", tags=["rooms"])


def _join_response(result: JoinResult) -> RoomJoinResponse:
    return RoomJoinResponse(
        room_code=result.room_code,
        player_id=result.player_id,
        session_id=result.session_id,
        side=result.side,
        status=result.game_state.status,
        waiting=result.waiting,
    )


def _room_manager(request: Request) -> RoomManager:
    return request.app.state.room_manager


@router.post("", response_model=RoomJoinResponse, status_code=status.HTTP_201_CREATED)
async def create_room(request: Request) -> RoomJoinResponse:
    return _join_response(await _room_manager(request).create_room())


@router.post(
    "/{room_code}/join",
    response_model=RoomJoinResponse,
    status_code=status.HTTP_200_OK,
)
async def join_room(room_code: str, request: Request) -> RoomJoinResponse:
    try:
        result = await _room_manager(request).join_room(room_code)
    except RoomNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RoomFullError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RoomError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _join_response(result)
