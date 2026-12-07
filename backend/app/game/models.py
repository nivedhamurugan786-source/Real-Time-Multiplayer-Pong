from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class GameStatus(str, Enum):
    WAITING = "waiting"
    RUNNING = "running"
    GAME_OVER = "game_over"


class PaddleSide(str, Enum):
    LEFT = "left"
    RIGHT = "right"


class Ball(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    # Coordinates may briefly leave the board so the engine can detect goals.
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)
    vx: float = Field(allow_inf_nan=False)
    vy: float = Field(allow_inf_nan=False)
    radius: float = Field(default=10.0, gt=0, allow_inf_nan=False)
    min_speed: float = Field(default=240.0, gt=0, allow_inf_nan=False)
    max_speed: float = Field(default=720.0, gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_speed_limits(self) -> "Ball":
        if self.min_speed > self.max_speed:
            raise ValueError("min_speed must not exceed max_speed")
        return self


class Paddle(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    x: float = Field(ge=0, allow_inf_nan=False)
    y: float = Field(ge=0, allow_inf_nan=False)
    width: float = Field(default=12.0, gt=0, allow_inf_nan=False)
    height: float = Field(default=100.0, gt=0, allow_inf_nan=False)
    speed: float = Field(default=420.0, gt=0, allow_inf_nan=False)


class GameState(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    width: float = Field(default=800.0, gt=0, allow_inf_nan=False)
    height: float = Field(default=600.0, gt=0, allow_inf_nan=False)
    ball: Ball
    left_paddle: Paddle
    right_paddle: Paddle
    left_score: int = Field(default=0, ge=0)
    right_score: int = Field(default=0, ge=0)
    winning_score: int = Field(default=5, gt=0)
    status: GameStatus = GameStatus.RUNNING

    @model_validator(mode="after")
    def validate_board_objects(self) -> "GameState":
        if self.ball.radius * 2 > min(self.width, self.height):
            raise ValueError("ball diameter must fit inside the game board")
        for name, paddle in (
            ("left_paddle", self.left_paddle),
            ("right_paddle", self.right_paddle),
        ):
            if paddle.x + paddle.width > self.width:
                raise ValueError(f"{name} must fit inside the game board")
            if paddle.height > self.height:
                raise ValueError(f"{name} height must fit inside the game board")
            if not (
                paddle.height / 2 <= paddle.y <= self.height - paddle.height / 2
            ):
                raise ValueError(f"{name} must start inside the game board")
        return self

    @classmethod
    def new_game(
        cls, width: float = 800.0, height: float = 600.0, winning_score: int = 5
    ) -> "GameState":
        paddle_width = 12.0
        paddle_height = min(100.0, height)
        margin = 30.0
        return cls(
            width=width,
            height=height,
            winning_score=winning_score,
            ball=Ball(x=width / 2, y=height / 2, vx=300.0, vy=0.0),
            left_paddle=Paddle(
                x=margin,
                y=height / 2,
                width=paddle_width,
                height=paddle_height,
            ),
            right_paddle=Paddle(
                x=width - margin - paddle_width,
                y=height / 2,
                width=paddle_width,
                height=paddle_height,
            ),
        )
