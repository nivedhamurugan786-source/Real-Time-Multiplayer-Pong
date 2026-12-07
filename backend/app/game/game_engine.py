import math

from app.game.models import Ball, GameState, GameStatus, Paddle, PaddleSide

UPDATE_RATE = 60
FIXED_DT = 1.0 / UPDATE_RATE
MAX_BOUNCE_ANGLE = math.radians(60)
SPEED_INCREASE = 20.0


class GameEngine:
    """Deterministic Pong simulation, independent of transport and web frameworks."""

    def new_game(self, width: float = 800.0, height: float = 600.0) -> GameState:
        return GameState.new_game(width=width, height=height)

    def move_paddle(
        self, state: GameState, side: PaddleSide | str, direction: int
    ) -> None:
        """Move a paddle by one fixed tick; direction must be -1, 0, or 1."""
        try:
            paddle_side = PaddleSide(side)
        except ValueError as exc:
            raise ValueError(f"unknown paddle side: {side!r}") from exc

        if type(direction) is not int or direction not in (-1, 0, 1):
            raise ValueError("direction must be one of -1, 0, or 1")
        if state.status is not GameStatus.RUNNING:
            return

        paddle = self._paddle_for(state, paddle_side)
        half_height = paddle.height / 2
        paddle.y = min(
            state.height - half_height,
            max(half_height, paddle.y + direction * paddle.speed * FIXED_DT),
        )

    def update(self, state: GameState) -> GameState:
        """Advance a running game by exactly one fixed simulation tick."""
        if state.status is not GameStatus.RUNNING:
            return state

        ball = state.ball
        ball.x += ball.vx * FIXED_DT
        ball.y += ball.vy * FIXED_DT

        self._collide_with_walls(state)
        self._collide_with_paddle(state, state.left_paddle, PaddleSide.LEFT)
        self._collide_with_paddle(state, state.right_paddle, PaddleSide.RIGHT)
        self._score_if_goal(state)
        return state

    @staticmethod
    def _paddle_for(state: GameState, side: PaddleSide) -> Paddle:
        return state.left_paddle if side is PaddleSide.LEFT else state.right_paddle

    @staticmethod
    def _collide_with_walls(state: GameState) -> None:
        ball = state.ball
        if ball.y - ball.radius < 0:
            ball.y = ball.radius
            ball.vy = abs(ball.vy)
        elif ball.y + ball.radius > state.height:
            ball.y = state.height - ball.radius
            ball.vy = -abs(ball.vy)

    @staticmethod
    def _collide_with_paddle(
        state: GameState, paddle: Paddle, side: PaddleSide
    ) -> None:
        ball = state.ball
        vertical_overlap = (
            ball.y + ball.radius >= paddle.y - paddle.height / 2
            and ball.y - ball.radius <= paddle.y + paddle.height / 2
        )
        if not vertical_overlap:
            return

        hit_left = side is PaddleSide.LEFT and ball.vx < 0 and (
            ball.x - ball.radius <= paddle.x + paddle.width
            and ball.x + ball.radius >= paddle.x
        )
        hit_right = side is PaddleSide.RIGHT and ball.vx > 0 and (
            ball.x + ball.radius >= paddle.x
            and ball.x - ball.radius <= paddle.x + paddle.width
        )
        if not hit_left and not hit_right:
            return

        impact = (ball.y - paddle.y) / (paddle.height / 2)
        impact = max(-1.0, min(1.0, impact))
        angle = impact * MAX_BOUNCE_ANGLE
        speed = min(
            ball.max_speed,
            max(ball.min_speed, math.hypot(ball.vx, ball.vy) + SPEED_INCREASE),
        )
        horizontal_direction = 1.0 if side is PaddleSide.LEFT else -1.0
        ball.vx = horizontal_direction * speed * math.cos(angle)
        ball.vy = speed * math.sin(angle)

        if side is PaddleSide.LEFT:
            ball.x = paddle.x + paddle.width + ball.radius
        else:
            ball.x = paddle.x - ball.radius

    @staticmethod
    def _score_if_goal(state: GameState) -> None:
        ball = state.ball
        scorer: PaddleSide | None = None
        if ball.x + ball.radius < 0:
            scorer = PaddleSide.RIGHT
        elif ball.x - ball.radius > state.width:
            scorer = PaddleSide.LEFT

        if scorer is None:
            return

        serve_direction = 1.0 if scorer is PaddleSide.LEFT else -1.0
        state.ball = Ball(
            x=state.width / 2,
            y=state.height / 2,
            vx=serve_direction * 300.0,
            vy=0.0,
            radius=ball.radius,
            min_speed=ball.min_speed,
            max_speed=ball.max_speed,
        )
        if scorer is PaddleSide.RIGHT:
            state.right_score += 1
        else:
            state.left_score += 1
        if max(state.left_score, state.right_score) >= state.winning_score:
            state.status = GameStatus.GAME_OVER
