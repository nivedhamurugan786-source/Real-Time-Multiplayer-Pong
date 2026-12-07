import type { GameState, GameStatus, PaddleSide } from "./game";

export type ConnectionStatus =
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected";

export type ClientMessage =
  | { type: "join"; player_id: string; session_id: string }
  | { type: "paddle_move"; direction: -1 | 0 | 1 }
  | { type: "rematch" }
  | { type: "ping" };

export type ServerMessage =
  | {
      type: "room_joined";
      room_code: string;
      player_id: string;
      side: PaddleSide;
      status: GameStatus;
    }
  | { type: "waiting"; connected_players?: number; reason?: string }
  | { type: "game_started"; room_code: string; state: GameState }
  | { type: "game_state"; state: GameState }
  | { type: "player_disconnected" }
  | { type: "game_over"; state: GameState }
  | { type: "error"; code: string; message: string }
  | { type: "pong" };
