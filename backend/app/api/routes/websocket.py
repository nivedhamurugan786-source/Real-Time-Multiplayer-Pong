import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.api.schemas import (
    IncomingMessage,
    JoinMessage,
    PaddleMoveMessage,
    PingMessage,
    RematchMessage,
    incoming_message_adapter,
)
from app.game.models import GameStatus
from app.rooms.room_manager import (
    DuplicateMembershipError,
    InvalidSessionError,
    RoomFullError,
    RoomError,
    RoomManager,
    RoomNotFoundError,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["websockets"])


@dataclass
class _RoomRuntime:
    connections: dict[str, WebSocket] = field(default_factory=dict)
    sessions: dict[str, str] = field(default_factory=dict)
    game_task: asyncio.Task[None] | None = None
    rematch_votes: set[str] = field(default_factory=set)
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class _InvalidMessage(Exception):
    pass


@router.websocket("/ws/{room_code}")
async def multiplayer_websocket(websocket: WebSocket, room_code: str) -> None:
    app = websocket.app
    player_id: str | None = None
    try:
        await websocket.accept()
        try:
            first_message = await _receive_message(websocket)
        except _InvalidMessage:
            await _send_error(websocket, "invalid_message", "Expected a valid join message.")
            await _close(websocket, 1008)
            return

        if not isinstance(first_message, JoinMessage):
            await _send_error(websocket, "join_required", "Send a join message first.")
            await _close(websocket, 1008)
            return

        runtime = None
        try:
            async with app.state.room_runtime_lock:
                joined = await app.state.room_manager.connect_player(
                    room_code,
                    first_message.player_id,
                    first_message.session_id,
                )
                player_id = joined.player_id
                runtime = app.state.room_runtimes.setdefault(
                    joined.room_code, _RoomRuntime()
                )
                runtime.connections[player_id] = websocket
                runtime.sessions[player_id] = first_message.session_id
                room = await app.state.room_manager.get_room(joined.room_code)
                send_ok = await _send_to(
                    websocket,
                    {
                        "type": "room_joined",
                        "room_code": joined.room_code,
                        "player_id": joined.player_id,
                        "side": joined.side.value,
                        "status": room.status.value,
                    },
                    runtime.send_lock,
                )
                if not send_ok:
                    return
                if room.status is GameStatus.WAITING:
                    send_ok = await _send_to(
                        websocket,
                        {
                            "type": "waiting",
                            "connected_players": sum(
                                player.connected for player in room.players
                            ),
                        },
                        runtime.send_lock,
                    )
                    if not send_ok:
                        return
        except RoomError as exc:
            await _send_error(websocket, _error_code(exc), str(exc))
            await _close(websocket, 1008)
            return

        room = await app.state.room_manager.get_room(joined.room_code)
        if room.status is GameStatus.RUNNING:
            await _broadcast(
                app,
                joined.room_code,
                {
                    "type": "game_started",
                    "room_code": joined.room_code,
                    "state": room.game_state.model_dump(mode="json"),
                },
            )
            await _ensure_game_loop(app, joined.room_code)
        elif room.status is GameStatus.GAME_OVER:
            await _send_to(
                websocket,
                {
                    "type": "game_over",
                    "state": room.game_state.model_dump(mode="json"),
                },
                runtime.send_lock,
            )

        while True:
            try:
                message = await _receive_message(websocket)
            except _InvalidMessage:
                await _send_error(
                    websocket, "invalid_message", "Message does not match the protocol."
                )
                await _close(websocket, 1008)
                return

            if isinstance(message, JoinMessage):
                await _send_error(
                    websocket, "already_joined", "This connection has already joined."
                )
                await _close(websocket, 1008)
                return
            if isinstance(message, PingMessage):
                if not await _send_to(
                    websocket, {"type": "pong"}, runtime.send_lock
                ):
                    await _remove_connection(
                        app, joined.room_code, joined.player_id, websocket
                    )
                    return
                continue
            if isinstance(message, PaddleMoveMessage):
                side = joined.side
                try:
                    await app.state.room_manager.update_game_state(
                        joined.room_code,
                        lambda state: app.state.game_engine.move_paddle(
                            state, side, message.direction
                        ),
                        player_id=joined.player_id,
                    )
                except RoomError as exc:
                    await _send_error(websocket, _error_code(exc), str(exc))
                    return
                continue
            if isinstance(message, RematchMessage):
                try:
                    await _request_rematch(
                        app, joined.room_code, joined.player_id, runtime
                    )
                except RoomError as exc:
                    await _send_error(websocket, _error_code(exc), str(exc))
                    return
    except (WebSocketDisconnect, RuntimeError, OSError):
        pass
    finally:
        if player_id is not None:
            await _remove_connection(app, room_code, player_id, websocket)


async def _receive_message(websocket: WebSocket) -> IncomingMessage:
    frame = await websocket.receive()
    raw_message = frame.get("text")
    if not isinstance(raw_message, str):
        raise _InvalidMessage
    try:
        return incoming_message_adapter.validate_json(raw_message)
    except (ValidationError, TypeError, ValueError) as exc:
        raise _InvalidMessage from exc


async def _request_rematch(
    app: Any, room_code: str, player_id: str, runtime: _RoomRuntime
) -> None:
    manager: RoomManager = app.state.room_manager
    async with app.state.room_runtime_lock:
        room = await manager.get_room(room_code)
        connected_player_ids = {
            player.player_id for player in room.players if player.connected
        }
        if (
            player_id not in connected_player_ids
            or player_id not in runtime.connections
        ):
            raise InvalidSessionError("player is not connected to this room")

        if room.status is not GameStatus.GAME_OVER:
            connection = runtime.connections.get(player_id)
            if connection is not None:
                await _send_to(
                    connection,
                    {
                        "type": "error",
                        "code": "rematch_unavailable",
                        "message": "A rematch is only available after game over.",
                    },
                    runtime.send_lock,
                )
            return

        if (
            len(connected_player_ids) != 2
            or set(runtime.connections) != connected_player_ids
        ):
            connection = runtime.connections[player_id]
            await _send_to(
                connection,
                {
                    "type": "error",
                    "code": "rematch_unavailable",
                    "message": "Both players must be connected to start a rematch.",
                },
                runtime.send_lock,
            )
            return

        runtime.rematch_votes.add(player_id)
        if len(runtime.rematch_votes) < 2:
            connection = runtime.connections.get(player_id)
            if connection is not None:
                await _send_to(
                    connection,
                    {"type": "waiting", "reason": "rematch_vote"},
                    runtime.send_lock,
                )
            return

        runtime.rematch_votes.clear()
        room = await manager.restart_game(room_code)
        message = {
            "type": "game_started",
            "room_code": room_code,
            "state": room.game_state.model_dump(mode="json"),
        }
        failed_connections = []
        for connected_player_id, connection in tuple(runtime.connections.items()):
            if not await _send_to(connection, message, runtime.send_lock):
                failed_connections.append((connected_player_id, connection))

    for failed_player_id, connection in failed_connections:
        await _remove_connection(app, room_code, failed_player_id, connection)
    await _ensure_game_loop(app, room_code)


async def _ensure_game_loop(app: Any, room_code: str) -> None:
    async with app.state.room_runtime_lock:
        runtime = app.state.room_runtimes.get(room_code)
        if runtime is None:
            return
        if runtime.game_task is not None and not runtime.game_task.done():
            return
        try:
            room = await app.state.room_manager.get_room(room_code)
        except RoomNotFoundError:
            return
        if (
            room.status is GameStatus.RUNNING
            and len(runtime.connections) == 2
        ):
            task = asyncio.create_task(
                _game_loop(app, room_code),
                name=f"pong-game:{room_code}",
            )
            task.add_done_callback(_log_task_failure)
            runtime.game_task = task


async def _game_loop(app: Any, room_code: str) -> None:
    should_check_restart = False
    loop = asyncio.get_running_loop()
    next_tick = loop.time()
    current_task = asyncio.current_task()
    try:
        while True:
            room = await app.state.room_manager.get_room(room_code)
            if room.status is not GameStatus.RUNNING:
                should_check_restart = room.status is GameStatus.WAITING
                return

            room = await app.state.room_manager.update_game_state(
                room_code, app.state.game_engine.update
            )
            state = room.game_state
            await _broadcast(
                app,
                room_code,
                {
                    "type": "game_state",
                    "state": state.model_dump(mode="json"),
                },
            )
            if room.status is GameStatus.GAME_OVER:
                await _broadcast(
                    app,
                    room_code,
                    {
                        "type": "game_over",
                        "state": state.model_dump(mode="json"),
                    },
                )
                should_check_restart = True
                return

            next_tick += app.state.fixed_dt
            delay = next_tick - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            elif delay < -app.state.fixed_dt:
                next_tick = loop.time()
    except RoomNotFoundError:
        return
    finally:
        async with app.state.room_runtime_lock:
            runtime = app.state.room_runtimes.get(room_code)
            if runtime is not None and runtime.game_task is current_task:
                runtime.game_task = None
                if not runtime.connections:
                    app.state.room_runtimes.pop(room_code, None)
        if should_check_restart:
            await _ensure_game_loop(app, room_code)


async def _broadcast(app: Any, room_code: str, message: dict[str, Any]) -> None:
    async with app.state.room_runtime_lock:
        runtime = app.state.room_runtimes.get(room_code)
        if runtime is None:
            return
        connections = tuple(runtime.connections.items())

    for player_id, connection in connections:
        if not await _send_to(connection, message, runtime.send_lock):
            await _remove_connection(app, room_code, player_id, connection)


async def _remove_connection(
    app: Any, room_code: str, player_id: str, websocket: WebSocket
) -> None:
    peers: tuple[tuple[str, WebSocket], ...] = ()
    changed = False
    async with app.state.room_runtime_lock:
        runtime = app.state.room_runtimes.get(room_code.upper())
        if runtime is None or runtime.connections.get(player_id) is not websocket:
            return
        runtime.connections.pop(player_id, None)
        session_id = runtime.sessions.pop(player_id, "")
        runtime.rematch_votes.clear()
        try:
            changed = await app.state.room_manager.disconnect_player(
                room_code, session_id
            )
        except RoomError:
            logger.info("Room or player was already removed while disconnecting")
        peers = tuple(runtime.connections.items())
        if not runtime.connections and runtime.game_task is None:
            app.state.room_runtimes.pop(room_code.upper(), None)

    if changed:
        message = {"type": "player_disconnected"}
        for peer_player_id, peer in peers:
            if not await _send_to(peer, message):
                await _remove_connection(app, room_code, peer_player_id, peer)


async def _send_error(websocket: WebSocket, code: str, message: str) -> None:
    await _send_to(websocket, {"type": "error", "code": code, "message": message})


async def _send_to(
    websocket: WebSocket,
    message: dict[str, Any],
    send_lock: asyncio.Lock | None = None,
) -> bool:
    try:
        if send_lock is None:
            await websocket.send_json(message)
        else:
            async with send_lock:
                await websocket.send_json(message)
        return True
    except (WebSocketDisconnect, RuntimeError, OSError):
        return False


async def _close(websocket: WebSocket, code: int) -> None:
    try:
        await websocket.close(code=code)
    except (RuntimeError, OSError):
        pass


def _error_code(error: RoomError) -> str:
    if isinstance(error, RoomNotFoundError):
        return "room_not_found"
    if isinstance(error, InvalidSessionError):
        return "invalid_session"
    if isinstance(error, DuplicateMembershipError):
        return "duplicate_connection"
    if isinstance(error, RoomFullError):
        return "room_full"
    return "room_error"


def _log_task_failure(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        logger.error("Room game loop failed", exc_info=error)
