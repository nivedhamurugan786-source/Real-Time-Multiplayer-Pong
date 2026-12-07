import asyncio
import secrets
import time
from dataclasses import dataclass
from typing import Callable

from app.game.game_engine import GameEngine
from app.game.models import GameState, GameStatus, PaddleSide

ROOM_CODE_LENGTH = 6
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomError(Exception):
    """Base error for room operations."""


class RoomNotFoundError(RoomError):
    """Raised when a room code does not identify an active room."""


class RoomFullError(RoomError):
    """Raised when both player slots are occupied."""


class InvalidSessionError(RoomError):
    """Raised when reconnect credentials do not match a room player."""


class DuplicateMembershipError(RoomError):
    """Raised when a player or session attempts to occupy multiple slots."""


@dataclass
class _Player:
    player_id: str
    session_id: str
    side: PaddleSide
    connected: bool = True
    disconnected_at: float | None = None


@dataclass
class _Room:
    code: str
    game_state: GameState
    created_at: float
    last_activity: float
    players: dict[PaddleSide, _Player | None]


@dataclass(frozen=True)
class PlayerView:
    player_id: str
    side: PaddleSide
    connected: bool


@dataclass(frozen=True)
class RoomView:
    room_code: str
    status: GameStatus
    players: tuple[PlayerView, ...]
    game_state: GameState


@dataclass(frozen=True)
class JoinResult:
    room_code: str
    player_id: str
    session_id: str
    side: PaddleSide
    waiting: bool
    game_state: GameState


class RoomManager:
    """Owns room membership and per-room state; game rules stay in GameEngine."""

    def __init__(
        self,
        *,
        reconnect_grace_period: float = 60.0,
        waiting_room_ttl: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,
        game_engine: GameEngine | None = None,
    ) -> None:
        if reconnect_grace_period <= 0:
            raise ValueError("reconnect_grace_period must be positive")
        if waiting_room_ttl <= 0:
            raise ValueError("waiting_room_ttl must be positive")

        self._reconnect_grace_period = reconnect_grace_period
        self._waiting_room_ttl = waiting_room_ttl
        self._clock = clock
        self._game_engine = game_engine or GameEngine()
        self._rooms: dict[str, _Room] = {}
        self._session_rooms: dict[str, str] = {}
        self._player_rooms: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def create_room(self) -> JoinResult:
        """Create a room and reserve Player 1's seat for its creator."""
        async with self._lock:
            now = self._clock()
            self._cleanup_expired_locked(now)

            code = self._generate_room_code()
            state = self._game_engine.new_game()
            state.status = GameStatus.WAITING
            room = _Room(
                code=code,
                game_state=state,
                created_at=now,
                last_activity=now,
                players={PaddleSide.LEFT: None, PaddleSide.RIGHT: None},
            )
            player = self._new_player(PaddleSide.LEFT, now)
            room.players[PaddleSide.LEFT] = player
            self._rooms[code] = room
            self._index_player(room, player)
            return self._join_result(room, player)

    async def join_room(
        self,
        room_code: str,
        *,
        player_id: str | None = None,
        session_id: str | None = None,
    ) -> JoinResult:
        """Join an open seat or reconnect with the player's issued credentials."""
        if (player_id is None) != (session_id is None):
            raise InvalidSessionError("player_id and session_id must be provided together")

        async with self._lock:
            now = self._clock()
            self._cleanup_expired_locked(now)
            room = self._get_room(room_code)

            if player_id is not None and session_id is not None:
                player = self._find_player(room, player_id, session_id)
                if player is None:
                    raise InvalidSessionError("credentials do not match a player in this room")
                return self._connect_player_locked(room, player, now)

            side = next(
                (candidate for candidate in PaddleSide if room.players[candidate] is None),
                None,
            )
            if side is None:
                raise RoomFullError("room already has two players")

            player = self._new_player(side, now)
            self._index_player(room, player)
            room.players[side] = player
            room.last_activity = now
            self._start_if_ready(room)
            return self._join_result(room, player)

    async def connect_player(
        self, room_code: str, player_id: str, session_id: str
    ) -> JoinResult:
        """Mark a reserved player connected after WebSocket authentication."""
        async with self._lock:
            now = self._clock()
            self._cleanup_expired_locked(now)
            room = self._get_room(room_code)
            player = self._find_player(room, player_id, session_id)
            if player is None:
                raise InvalidSessionError("credentials do not match a player in this room")
            return self._connect_player_locked(room, player, now)

    async def disconnect_player(self, room_code: str, session_id: str) -> bool:
        """Mark a player disconnected; return False if already disconnected."""
        async with self._lock:
            now = self._clock()
            room = self._get_room(room_code)
            player = next(
                (
                    candidate
                    for candidate in room.players.values()
                    if candidate is not None and candidate.session_id == session_id
                ),
                None,
            )
            if player is None:
                raise InvalidSessionError("session does not belong to a player in this room")
            if not player.connected:
                return False

            player.connected = False
            player.disconnected_at = now
            room.last_activity = now
            if room.game_state.status is not GameStatus.GAME_OVER:
                room.game_state.status = GameStatus.WAITING
            return True

    async def get_room(self, room_code: str) -> RoomView:
        """Return a detached view; callers cannot mutate the manager's state."""
        async with self._lock:
            room = self._get_room(room_code)
            return self._room_view(room)

    async def cleanup_expired_rooms(self) -> int:
        """Prune expired disconnected seats and stale one-player waiting rooms."""
        async with self._lock:
            return self._cleanup_expired_locked(self._clock())

    async def update_game_state(
        self,
        room_code: str,
        update: Callable[[GameState], object],
        *,
        player_id: str | None = None,
    ) -> RoomView:
        """Apply one synchronous game operation atomically and return a snapshot."""
        async with self._lock:
            room = self._get_room(room_code)
            if player_id is not None:
                player = next(
                    (
                        candidate
                        for candidate in room.players.values()
                        if candidate is not None
                        and candidate.player_id == player_id
                        and candidate.connected
                    ),
                    None,
                )
                if player is None:
                    raise InvalidSessionError("player is not connected to this room")
            update(room.game_state)
            return self._room_view(room)

    async def restart_game(self, room_code: str) -> RoomView:
        """Reset a completed match after both connected players request a rematch."""
        async with self._lock:
            room = self._get_room(room_code)
            if room.game_state.status is not GameStatus.GAME_OVER:
                raise RoomError("the game is not over")
            if not all(
                player is not None and player.connected
                for player in room.players.values()
            ):
                raise RoomError("both players must be connected to start a rematch")
            room.game_state = self._game_engine.new_game()
            room.last_activity = self._clock()
            return self._room_view(room)

    def _cleanup_expired_locked(self, now: float) -> int:
        rooms_removed = 0
        for room in tuple(self._rooms.values()):
            expired_player = False
            for side, player in tuple(room.players.items()):
                if (
                    player is not None
                    and not player.connected
                    and player.disconnected_at is not None
                    and now - player.disconnected_at >= self._reconnect_grace_period
                ):
                    self._unindex_player(player)
                    room.players[side] = None
                    expired_player = True

            if expired_player:
                room.last_activity = now
                if room.game_state.status is not GameStatus.GAME_OVER:
                    room.game_state.status = GameStatus.WAITING

            occupants = [player for player in room.players.values() if player is not None]
            empty = not occupants
            stale_waiting_room = (
                room.game_state.status is GameStatus.WAITING
                and len(occupants) == 1
                and occupants[0].connected
                and now - room.last_activity >= self._waiting_room_ttl
            )
            if empty or stale_waiting_room:
                self._remove_room(room)
                rooms_removed += 1
        return rooms_removed

    def _generate_room_code(self) -> str:
        for _ in range(100):
            code = "".join(
                secrets.choice(ROOM_CODE_ALPHABET)
                for _ in range(ROOM_CODE_LENGTH)
            )
            if code not in self._rooms:
                return code
        raise RuntimeError("could not generate a unique room code")

    @staticmethod
    def _new_player(side: PaddleSide, now: float) -> _Player:
        return _Player(
            player_id=secrets.token_urlsafe(12),
            session_id=secrets.token_urlsafe(32),
            side=side,
            connected=False,
            disconnected_at=now,
        )

    @staticmethod
    def _connect_player_locked(
        room: _Room, player: _Player, now: float
    ) -> JoinResult:
        if player.connected:
            raise DuplicateMembershipError("player is already connected")
        player.connected = True
        player.disconnected_at = None
        room.last_activity = now
        RoomManager._start_if_ready(room)
        return RoomManager._join_result(room, player)

    def _index_player(self, room: _Room, player: _Player) -> None:
        if player.player_id in self._player_rooms or player.session_id in self._session_rooms:
            raise DuplicateMembershipError("player or session is already in a room")
        self._player_rooms[player.player_id] = room.code
        self._session_rooms[player.session_id] = room.code

    def _unindex_player(self, player: _Player) -> None:
        self._player_rooms.pop(player.player_id, None)
        self._session_rooms.pop(player.session_id, None)

    def _remove_room(self, room: _Room) -> None:
        self._rooms.pop(room.code, None)
        for player in room.players.values():
            if player is not None:
                self._unindex_player(player)

    def _get_room(self, room_code: str) -> _Room:
        code = room_code.strip().upper()
        room = self._rooms.get(code)
        if room is None:
            raise RoomNotFoundError(f"room {code!r} does not exist")
        return room

    @staticmethod
    def _find_player(
        room: _Room, player_id: str, session_id: str
    ) -> _Player | None:
        return next(
            (
                player
                for player in room.players.values()
                if player is not None
                and player.player_id == player_id
                and player.session_id == session_id
            ),
            None,
        )

    @staticmethod
    def _start_if_ready(room: _Room) -> None:
        if all(
            player is not None and player.connected
            for player in room.players.values()
        ):
            if room.game_state.status is GameStatus.WAITING:
                room.game_state.status = GameStatus.RUNNING

    @staticmethod
    def _join_result(room: _Room, player: _Player) -> JoinResult:
        return JoinResult(
            room_code=room.code,
            player_id=player.player_id,
            session_id=player.session_id,
            side=player.side,
            waiting=room.game_state.status is GameStatus.WAITING,
            game_state=room.game_state.model_copy(deep=True),
        )

    @staticmethod
    def _room_view(room: _Room) -> RoomView:
        players = tuple(
            PlayerView(
                player_id=player.player_id,
                side=player.side,
                connected=player.connected,
            )
            for player in room.players.values()
            if player is not None
        )
        return RoomView(
            room_code=room.code,
            status=room.game_state.status,
            players=players,
            game_state=room.game_state.model_copy(deep=True),
        )
