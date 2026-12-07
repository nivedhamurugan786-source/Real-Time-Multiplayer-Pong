import math

import pytest
from pydantic import ValidationError

from app.game.game_engine import FIXED_DT, GameEngine
from app.game.models import Ball, GameState, GameStatus, PaddleSide


@pytest.fixture
def engine() -> GameEngine:
    return GameEngine()


def test_update_advances_ball_by_fixed_interval(engine: GameEngine) -> None:
    state = engine.new_game()
    initial_x = state.ball.x
    state.ball.vx = 120.0

    engine.update(state)

    assert state.ball.x == pytest.approx(initial_x + 120.0 * FIXED_DT)


@pytest.mark.parametrize(
    ("initial_y", "initial_vy", "expected_y", "expected_vy"),
    [(5.0, -60.0, 10.0, 60.0), (595.0, 60.0, 590.0, -60.0)],
)
def test_ball_bounces_off_top_and_bottom_walls(
    engine: GameEngine,
    initial_y: float,
    initial_vy: float,
    expected_y: float,
    expected_vy: float,
) -> None:
    state = engine.new_game()
    state.ball.y = initial_y
    state.ball.vy = initial_vy

    engine.update(state)

    assert state.ball.y == pytest.approx(expected_y)
    assert state.ball.vy == expected_vy


def test_paddle_bounce_angle_depends_on_impact_position(engine: GameEngine) -> None:
    state = engine.new_game()
    paddle = state.left_paddle
    state.ball.x = paddle.x + paddle.width + state.ball.radius + 1
    state.ball.y = paddle.y - paddle.height / 4
    state.ball.vx = -300.0
    state.ball.vy = 0.0

    engine.update(state)

    assert state.ball.vx > 0
    assert state.ball.vy < 0
    assert math.hypot(state.ball.vx, state.ball.vy) == pytest.approx(320.0)


@pytest.mark.parametrize(
    ("incoming_speed", "expected_speed"), [(30.0, 240.0), (710.0, 720.0)]
)
def test_right_paddle_bounce_respects_ball_speed_limits(
    engine: GameEngine, incoming_speed: float, expected_speed: float
) -> None:
    state = engine.new_game()
    paddle = state.right_paddle
    state.ball.x = paddle.x - state.ball.radius - 0.1
    state.ball.y = paddle.y
    state.ball.vx = incoming_speed
    state.ball.vy = 0.0

    engine.update(state)

    assert state.ball.vx < 0
    assert math.hypot(state.ball.vx, state.ball.vy) == pytest.approx(expected_speed)


def test_paddle_movement_is_clamped_and_rejects_invalid_input(
    engine: GameEngine,
) -> None:
    state = engine.new_game()
    state.left_paddle.y = state.left_paddle.height / 2

    engine.move_paddle(state, PaddleSide.LEFT, -1)
    assert state.left_paddle.y == state.left_paddle.height / 2

    engine.move_paddle(state, PaddleSide.LEFT, 1)
    assert state.left_paddle.y > state.left_paddle.height / 2

    state.left_paddle.y = state.height - state.left_paddle.height / 2
    engine.move_paddle(state, PaddleSide.LEFT, 1)
    assert state.left_paddle.y == state.height - state.left_paddle.height / 2

    with pytest.raises(ValueError, match="direction"):
        engine.move_paddle(state, PaddleSide.LEFT, 2)
    with pytest.raises(ValueError, match="paddle side"):
        engine.move_paddle(state, "center", 0)


def test_goal_increments_score_resets_ball_and_serves_again(
    engine: GameEngine,
) -> None:
    state = engine.new_game()
    state.ball.x = 1
    state.ball.vx = -720.0

    engine.update(state)

    assert state.right_score == 1
    assert (state.ball.x, state.ball.y) == (state.width / 2, state.height / 2)
    assert state.ball.vx < 0
    assert state.status is GameStatus.RUNNING


@pytest.mark.parametrize(
    ("scoring_side", "expected_serve_vx"),
    [("left", 300.0), ("right", -300.0)],
)
def test_first_to_five_sets_game_over_and_stops_updates(
    engine: GameEngine, scoring_side: str, expected_serve_vx: float
) -> None:
    state = engine.new_game()
    state.ball.y = 100
    if scoring_side == "left":
        state.left_score = 4
        state.ball.x = state.width - 1
        state.ball.vx = 720.0
        expected_scores = (5, 0)
    else:
        state.right_score = 4
        state.ball.x = 1
        state.ball.vx = -720.0
        expected_scores = (0, 5)

    engine.update(state)
    ball_position = (state.ball.x, state.ball.y)
    engine.update(state)

    assert (state.left_score, state.right_score) == expected_scores
    assert state.status is GameStatus.GAME_OVER
    assert ball_position == (state.width / 2, state.height / 2)
    assert state.ball.vx == expected_serve_vx

    engine.update(state)

    assert (state.left_score, state.right_score) == expected_scores
    assert (state.ball.x, state.ball.y) == ball_position


def test_models_reject_invalid_speed_limits() -> None:
    with pytest.raises(ValidationError, match="min_speed"):
        Ball(x=100, y=100, vx=1, vy=1, min_speed=500, max_speed=400)


def test_ball_model_rejects_non_finite_coordinates() -> None:
    with pytest.raises(ValidationError):
        Ball(x=float("nan"), y=100, vx=1, vy=1)


def test_transient_ball_position_outside_court_is_serializable(
    engine: GameEngine,
) -> None:
    state = engine.new_game()
    state.ball.x = state.width - state.ball.radius + 1
    state.ball.vx = 300.0

    engine.update(state)
    state.status = GameStatus.WAITING

    assert state.ball.x > state.width - state.ball.radius
    assert state.model_dump(mode="json")["status"] == "waiting"
