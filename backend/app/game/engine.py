"""Compatibility imports for the framework-independent Pong game engine."""

from app.game.game_engine import GameEngine, FIXED_DT
from app.game.models import Ball, GameState, GameStatus, Paddle, PaddleSide

__all__ = [
    "Ball",
    "FIXED_DT",
    "GameEngine",
    "GameState",
    "GameStatus",
    "Paddle",
    "PaddleSide",
]
