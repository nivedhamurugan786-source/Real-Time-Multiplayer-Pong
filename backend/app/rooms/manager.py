"""Compatibility imports for the asynchronous room manager."""

from app.rooms.room_manager import (
    DuplicateMembershipError,
    InvalidSessionError,
    JoinResult,
    PlayerView,
    RoomFullError,
    RoomManager,
    RoomNotFoundError,
    RoomView,
)

__all__ = [
    "DuplicateMembershipError",
    "InvalidSessionError",
    "JoinResult",
    "PlayerView",
    "RoomFullError",
    "RoomManager",
    "RoomNotFoundError",
    "RoomView",
]
