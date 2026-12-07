import type { GameStatus, PaddleSide } from "./game";

export interface RoomInformation {
  room_code: string;
  player_id: string;
  session_id: string;
  side: PaddleSide;
  status: GameStatus;
  waiting: boolean;
}
