import asyncio
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes.websocket import (
    _RoomRuntime,
    _game_loop,
    _remove_connection,
    _request_rematch,
)
from app.game.game_engine import FIXED_DT, GameEngine
from app.game.models import GameState, GameStatus
from app.rooms.room_manager import InvalidSessionError, RoomManager


class _FakeWebSocket:
    def __init__(self) -> None:
        self.messages: list[dict] = []

    async def send_json(self, message: dict) -> None:
        self.messages.append(message)


class _ScoringEngine(GameEngine):
    def new_game(self, width: float = 800.0, height: float = 600.0) -> GameState:
        state = super().new_game(width, height)
        state.left_score = 4
        state.ball.x = state.width - 1
        state.ball.y = 100
        state.ball.vx = 720
        return state


def _receive_type(websocket, expected_type: str) -> dict:
    for _ in range(30):
        message = websocket.receive_json()
        if message.get("type") == expected_type:
            return message
    pytest.fail(f"did not receive {expected_type!r} event")


def _receive_state_with_paddle_moved(websocket, side: str, initial_y: float) -> dict:
    for _ in range(30):
        message = websocket.receive_json()
        if (
            message.get("type") == "game_state"
            and message["state"][f"{side}_paddle"]["y"] < initial_y
        ):
            return message
    pytest.fail(f"did not receive a {side} paddle movement update")


def _join_socket(websocket, credentials: dict) -> None:
    websocket.send_json(
        {
            "type": "join",
            "player_id": credentials["player_id"],
            "session_id": credentials["session_id"],
        }
    )


def test_http_room_creation_and_websocket_gameplay_flow() -> None:
    with TestClient(app) as client:
        owner_response = client.post("/rooms")
        assert owner_response.status_code == 201
        owner = owner_response.json()
        assert owner["waiting"] is True

        guest_response = client.post(f"/rooms/{owner['room_code']}/join")
        assert guest_response.status_code == 200
        guest = guest_response.json()
        assert guest["side"] == "right"

        with client.websocket_connect(f"/ws/{owner['room_code']}") as owner_ws:
            _join_socket(owner_ws, owner)
            assert _receive_type(owner_ws, "room_joined")["side"] == "left"
            assert _receive_type(owner_ws, "waiting")["connected_players"] == 1

            with client.websocket_connect(f"/ws/{owner['room_code']}") as guest_ws:
                _join_socket(guest_ws, guest)
                assert _receive_type(guest_ws, "room_joined")["side"] == "right"
                assert _receive_type(guest_ws, "game_started")["state"]["status"] == "running"
                assert _receive_type(owner_ws, "game_started")["state"]["status"] == "running"
                assert _receive_type(guest_ws, "game_state")["state"]["status"] == "running"
                assert _receive_type(owner_ws, "game_state")["state"]["status"] == "running"
                runtime = client.app.state.room_runtimes[owner["room_code"]]
                assert runtime.game_task is not None

                guest_ws.send_json({"type": "paddle_move", "direction": -1})
                guest_ws.send_json({"type": "ping"})
                assert _receive_type(guest_ws, "pong") == {"type": "pong"}
                guest_state = _receive_state_with_paddle_moved(
                    guest_ws, "right", initial_y=300
                )
                owner_state = _receive_state_with_paddle_moved(
                    owner_ws, "right", initial_y=300
                )
                assert guest_state["state"]["right_paddle"]["y"] < 300
                assert guest_state["state"]["left_paddle"]["y"] == 300
                assert owner_state["state"]["right_paddle"]["y"] < 300
                assert owner_state["state"]["left_paddle"]["y"] == 300

            assert _receive_type(owner_ws, "player_disconnected") == {
                "type": "player_disconnected"
            }


def test_websocket_rejects_unexpected_message_fields() -> None:
    with TestClient(app) as client:
        credentials = client.post("/rooms").json()
        with client.websocket_connect(f"/ws/{credentials['room_code']}") as websocket:
            _join_socket(websocket, credentials)
            _receive_type(websocket, "room_joined")
            _receive_type(websocket, "waiting")

            websocket.send_json(
                {"type": "paddle_move", "direction": 1, "ball_x": 100}
            )
            error = _receive_type(websocket, "error")

            assert error["code"] == "invalid_message"
            assert "protocol" in error["message"]


def test_websocket_rejects_binary_protocol_messages() -> None:
    with TestClient(app) as client:
        credentials = client.post("/rooms").json()
        with client.websocket_connect(f"/ws/{credentials['room_code']}") as websocket:
            _join_socket(websocket, credentials)
            _receive_type(websocket, "room_joined")
            _receive_type(websocket, "waiting")
            websocket.send_bytes(b'{"type":"ping"}')

            error = _receive_type(websocket, "error")

            assert error["code"] == "invalid_message"


def test_room_join_endpoint_returns_not_found_for_unknown_code() -> None:
    with TestClient(app) as client:
        response = client.post("/rooms/NOPE22/join")

    assert response.status_code == 404
    assert "does not exist" in response.json()["detail"]


def test_rematch_starts_only_after_both_players_vote() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        owner = await manager.create_room()
        guest = await manager.join_room(owner.room_code)
        await manager.connect_player(
            owner.room_code, owner.player_id, owner.session_id
        )
        await manager.connect_player(
            owner.room_code, guest.player_id, guest.session_id
        )
        await manager.update_game_state(
            owner.room_code, lambda state: setattr(state, "status", GameStatus.GAME_OVER)
        )

        owner_socket = _FakeWebSocket()
        guest_socket = _FakeWebSocket()
        runtime = _RoomRuntime(
            connections={
                owner.player_id: owner_socket,
                guest.player_id: guest_socket,
            }
        )
        fake_app = SimpleNamespace(
            state=SimpleNamespace(
                room_manager=manager,
                room_runtime_lock=asyncio.Lock(),
                room_runtimes={owner.room_code: runtime},
                game_engine=GameEngine(),
                fixed_dt=FIXED_DT,
            )
        )

        await _request_rematch(fake_app, owner.room_code, owner.player_id, runtime)
        room = await manager.get_room(owner.room_code)
        assert room.status is GameStatus.GAME_OVER
        assert owner_socket.messages[-1]["type"] == "waiting"

        await _request_rematch(fake_app, owner.room_code, guest.player_id, runtime)
        room = await manager.get_room(owner.room_code)
        assert room.status is GameStatus.RUNNING
        assert owner_socket.messages[-1]["type"] == "game_started"
        assert guest_socket.messages[-1]["type"] == "game_started"
        restarted_state = owner_socket.messages[-1]["state"]
        assert restarted_state["left_score"] == 0
        assert restarted_state["right_score"] == 0
        assert restarted_state["ball"]["x"] == restarted_state["width"] / 2
        assert restarted_state["ball"]["y"] == restarted_state["height"] / 2
        assert restarted_state["left_paddle"]["y"] == restarted_state["height"] / 2
        assert restarted_state["right_paddle"]["y"] == restarted_state["height"] / 2

        task = runtime.game_task
        assert task is not None
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(scenario())


def test_game_over_broadcasts_final_score_and_stops_the_loop() -> None:
    async def scenario() -> None:
        engine = _ScoringEngine()
        manager = RoomManager(game_engine=engine)
        owner = await manager.create_room()
        guest = await manager.join_room(owner.room_code)
        await manager.connect_player(owner.room_code, owner.player_id, owner.session_id)
        await manager.connect_player(owner.room_code, guest.player_id, guest.session_id)

        owner_socket = _FakeWebSocket()
        guest_socket = _FakeWebSocket()
        runtime = _RoomRuntime(
            connections={
                owner.player_id: owner_socket,
                guest.player_id: guest_socket,
            }
        )
        fake_app = SimpleNamespace(
            state=SimpleNamespace(
                room_manager=manager,
                room_runtime_lock=asyncio.Lock(),
                room_runtimes={owner.room_code: runtime},
                game_engine=engine,
                fixed_dt=FIXED_DT,
            )
        )

        await _game_loop(fake_app, owner.room_code)

        room = await manager.get_room(owner.room_code)
        assert room.status is GameStatus.GAME_OVER
        assert room.game_state.left_score == 5
        assert room.game_state.right_score == 0
        assert runtime.game_task is None
        for socket in (owner_socket, guest_socket):
            final_update = next(
                message["state"]
                for message in socket.messages
                if message["type"] == "game_state"
            )
            final_state = next(
                message["state"]
                for message in socket.messages
                if message["type"] == "game_over"
            )
            assert final_update["left_score"] == 5
            assert final_update["status"] == "game_over"
            assert final_state["left_score"] == 5
            assert final_state["status"] == "game_over"
            assert final_state["ball"]["x"] == final_state["width"] / 2
            assert final_state["ball"]["y"] == final_state["height"] / 2
            assert [message["type"] for message in socket.messages].count(
                "game_over"
            ) == 1

    asyncio.run(scenario())


def test_rematch_rejects_non_players_and_clears_votes_when_player_leaves() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        owner = await manager.create_room()
        guest = await manager.join_room(owner.room_code)
        await manager.connect_player(owner.room_code, owner.player_id, owner.session_id)
        await manager.connect_player(owner.room_code, guest.player_id, guest.session_id)
        await manager.update_game_state(
            owner.room_code,
            lambda state: setattr(state, "status", GameStatus.GAME_OVER),
        )

        owner_socket = _FakeWebSocket()
        guest_socket = _FakeWebSocket()
        runtime = _RoomRuntime(
            connections={
                owner.player_id: owner_socket,
                guest.player_id: guest_socket,
            },
            sessions={
                owner.player_id: owner.session_id,
                guest.player_id: guest.session_id,
            },
            rematch_votes={owner.player_id, guest.player_id},
        )
        fake_app = SimpleNamespace(
            state=SimpleNamespace(
                room_manager=manager,
                room_runtime_lock=asyncio.Lock(),
                room_runtimes={owner.room_code: runtime},
            )
        )

        with pytest.raises(InvalidSessionError):
            await _request_rematch(
                fake_app, owner.room_code, "not-a-room-player", runtime
            )

        await _remove_connection(
            fake_app, owner.room_code, guest.player_id, guest_socket
        )

        assert runtime.rematch_votes == set()
        assert owner_socket.messages[-1] == {"type": "player_disconnected"}
        await _request_rematch(fake_app, owner.room_code, owner.player_id, runtime)
        assert runtime.rematch_votes == set()
        assert owner_socket.messages[-1]["code"] == "rematch_unavailable"

    asyncio.run(scenario())
