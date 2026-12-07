export type GameStatus = "waiting" | "running" | "game_over";
export type PaddleSide = "left" | "right";

export interface Player {
  player_id: string;
  side: PaddleSide;
  connected: boolean;
}

export interface Ball {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  min_speed: number;
  max_speed: number;
}

export interface Paddle {
  x: number;
  y: number;
  width: number;
  height: number;
  speed: number;
}

export interface GameState {
  width: number;
  height: number;
  ball: Ball;
  left_paddle: Paddle;
  right_paddle: Paddle;
  left_score: number;
  right_score: number;
  winning_score: number;
  status: GameStatus;
}
