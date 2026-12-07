import asyncio

import pytest

from app.game.models import GameStatus, PaddleSide
from app.rooms.room_manager import (
    DuplicateMembershipError,
    InvalidSessionError,
    RoomFullError,
    RoomManager,
    RoomNotFoundError,
)


def run(coroutine):
    return asyncio.run(coroutine)


def test_room_creation_and_join_start_game_with_two_players() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        creator = await manager.create_room()

        assert len(creator.room_code) == 6
        assert creator.side is PaddleSide.LEFT
        assert creator.waiting is True
        assert creator.game_state.status is GameStatus.WAITING

        guest = await manager.join_room(creator.room_code.lower())
        assert guest.waiting is True
        await manager.connect_player(
            creator.room_code, creator.player_id, creator.session_id
        )
        guest = await manager.connect_player(
            creator.room_code, guest.player_id, guest.session_id
        )
        room = await manager.get_room(creator.room_code)

        assert guest.side is PaddleSide.RIGHT
        assert guest.waiting is False
        assert room.status is GameStatus.RUNNING
        assert len(room.players) == 2
        assert room.game_state is not creator.game_state

    run(scenario())


def test_room_codes_are_unique_and_third_player_is_rejected() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        first = await manager.create_room()
        second = await manager.create_room()
        await manager.join_room(first.room_code)

        assert first.room_code != second.room_code
        with pytest.raises(RoomFullError):
            await manager.join_room(first.room_code)

    run(scenario())


def test_simultaneous_joins_only_allocate_one_remaining_seat() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        owner = await manager.create_room()
        results = await asyncio.gather(
            manager.join_room(owner.room_code),
            manager.join_room(owner.room_code),
            return_exceptions=True,
        )

        assert sum(not isinstance(result, Exception) for result in results) == 1
        assert sum(isinstance(result, RoomFullError) for result in results) == 1
        room = await manager.get_room(owner.room_code)
        assert len(room.players) == 2

    run(scenario())


def test_disconnect_reconnect_preserves_player_slot_and_game_state() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        owner = await manager.create_room()
        guest = await manager.join_room(owner.room_code)
        await manager.connect_player(
            owner.room_code, owner.player_id, owner.session_id
        )
        guest = await manager.connect_player(
            owner.room_code, guest.player_id, guest.session_id
        )
        await manager.update_game_state(
            owner.room_code, lambda state: setattr(state, "left_score", 2)
        )
        assert await manager.disconnect_player(owner.room_code, guest.session_id)

        waiting_room = await manager.get_room(owner.room_code)
        assert waiting_room.status is GameStatus.WAITING
        assert waiting_room.game_state.left_score == 2

        reconnected = await manager.join_room(
            owner.room_code,
            player_id=guest.player_id,
            session_id=guest.session_id,
        )
        room = await manager.get_room(owner.room_code)

        assert reconnected.side is PaddleSide.RIGHT
        assert reconnected.waiting is False
        assert room.status is GameStatus.RUNNING
        assert room.game_state.left_score == 2
        assert all(player.connected for player in room.players)

    run(scenario())


def test_duplicate_active_session_is_rejected() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        owner = await manager.create_room()
        await manager.connect_player(
            owner.room_code, owner.player_id, owner.session_id
        )

        with pytest.raises(DuplicateMembershipError):
            await manager.join_room(
                owner.room_code,
                player_id=owner.player_id,
                session_id=owner.session_id,
            )

    run(scenario())


def test_expired_session_is_removed_and_seat_can_be_reused() -> None:
    async def scenario() -> None:
        now = [0.0]
        manager = RoomManager(
            reconnect_grace_period=10,
            clock=lambda: now[0],
        )
        owner = await manager.create_room()
        guest = await manager.join_room(owner.room_code)
        await manager.connect_player(
            owner.room_code, owner.player_id, owner.session_id
        )
        guest = await manager.connect_player(
            owner.room_code, guest.player_id, guest.session_id
        )
        await manager.disconnect_player(owner.room_code, guest.session_id)
        now[0] = 10

        assert await manager.cleanup_expired_rooms() == 0
        replacement = await manager.join_room(owner.room_code)

        assert replacement.side is PaddleSide.RIGHT
        with pytest.raises(InvalidSessionError):
            await manager.join_room(
                owner.room_code,
                player_id=guest.player_id,
                session_id=guest.session_id,
            )

    run(scenario())


def test_cleanup_removes_fully_abandoned_and_stale_waiting_rooms() -> None:
    async def scenario() -> None:
        now = [0.0]
        manager = RoomManager(
            reconnect_grace_period=10,
            waiting_room_ttl=20,
            clock=lambda: now[0],
        )
        abandoned_owner = await manager.create_room()
        waiting_owner = await manager.create_room()
        await manager.connect_player(
            abandoned_owner.room_code,
            abandoned_owner.player_id,
            abandoned_owner.session_id,
        )
        await manager.connect_player(
            waiting_owner.room_code,
            waiting_owner.player_id,
            waiting_owner.session_id,
        )
        await manager.disconnect_player(
            abandoned_owner.room_code, abandoned_owner.session_id
        )
        now[0] = 10

        assert await manager.cleanup_expired_rooms() == 1
        with pytest.raises(RoomNotFoundError):
            await manager.get_room(abandoned_owner.room_code)

        now[0] = 30
        assert await manager.cleanup_expired_rooms() == 1
        with pytest.raises(RoomNotFoundError):
            await manager.get_room(waiting_owner.room_code)

    run(scenario())


def test_stale_waiting_timeout_does_not_cut_short_reconnect_grace() -> None:
    async def scenario() -> None:
        now = [0.0]
        manager = RoomManager(
            reconnect_grace_period=60,
            waiting_room_ttl=10,
            clock=lambda: now[0],
        )
        owner = await manager.create_room()
        await manager.connect_player(
            owner.room_code, owner.player_id, owner.session_id
        )
        await manager.disconnect_player(owner.room_code, owner.session_id)
        now[0] = 10

        assert await manager.cleanup_expired_rooms() == 0
        room = await manager.get_room(owner.room_code)
        assert room.players[0].connected is False

    run(scenario())


def test_room_snapshot_does_not_expose_session_or_share_mutable_state() -> None:
    async def scenario() -> None:
        manager = RoomManager()
        owner = await manager.create_room()
        view = await manager.get_room(owner.room_code)
        view.game_state.left_score = 4

        fresh_view = await manager.get_room(owner.room_code)
        assert fresh_view.game_state.left_score == 0
        assert not hasattr(fresh_view.players[0], "session_id")

    run(scenario())
