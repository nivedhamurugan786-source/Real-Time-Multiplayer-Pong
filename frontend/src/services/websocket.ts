import type { GameState, GameStatus, PaddleSide } from "../types/game";
import type { RoomInformation } from "../types/room";
import type { ClientMessage, ServerMessage } from "../types/websocket";
import { getRoomWebSocketUrl } from "./api";

export interface SocketHandlers {
  onOpen: () => void;
  onClose: (code: number, reason: string) => void;
  onError: () => void;
  onMessage: (message: ServerMessage) => void;
  onInvalidMessage: () => void;
}

export function connectToRoom(
  room: RoomInformation,
  handlers: SocketHandlers,
): WebSocket {
  const socket = new WebSocket(getRoomWebSocketUrl(room.room_code));
  socket.addEventListener("open", () => {
    sendClientMessage(socket, {
      type: "join",
      player_id: room.player_id,
      session_id: room.session_id,
    });
    handlers.onOpen();
  });
  socket.addEventListener("message", (event: MessageEvent<unknown>) => {
    if (typeof event.data !== "string") {
      handlers.onInvalidMessage();
      return;
    }
    let payload: unknown;
    try {
      payload = JSON.parse(event.data);
    } catch {
      handlers.onInvalidMessage();
      return;
    }
    if (!isServerMessage(payload)) {
      handlers.onInvalidMessage();
      return;
    }
    handlers.onMessage(payload);
  });
  socket.addEventListener("close", (event) => {
    handlers.onClose(event.code, event.reason);
  });
  socket.addEventListener("error", () => handlers.onError());
  return socket;
}

export function sendClientMessage(
  socket: WebSocket,
  message: ClientMessage,
): boolean {
  if (socket.readyState !== WebSocket.OPEN) {
    return false;
  }
  try {
    socket.send(JSON.stringify(message));
    return true;
  } catch {
    return false;
  }
}

function isServerMessage(value: unknown): value is ServerMessage {
  if (!isRecord(value) || typeof value.type !== "string") {
    return false;
  }
  switch (value.type) {
    case "room_joined":
      return (
        typeof value.room_code === "string" &&
        typeof value.player_id === "string" &&
        isPaddleSide(value.side) &&
        isGameStatus(value.status)
      );
    case "waiting":
      return (
        (value.connected_players === undefined ||
          Number.isInteger(value.connected_players)) &&
        (value.reason === undefined || typeof value.reason === "string")
      );
    case "game_started":
      return typeof value.room_code === "string" && isGameState(value.state);
    case "game_state":
    case "game_over":
      return isGameState(value.state);
    case "player_disconnected":
    case "pong":
      return true;
    case "error":
      return typeof value.code === "string" && typeof value.message === "string";
    default:
      return false;
  }
}

function isGameState(value: unknown): value is GameState {
  return (
    isRecord(value) &&
    isNumber(value.width) &&
    isNumber(value.height) &&
    isBall(value.ball) &&
    isPaddle(value.left_paddle) &&
    isPaddle(value.right_paddle) &&
    Number.isInteger(value.left_score) &&
    Number.isInteger(value.right_score) &&
    Number.isInteger(value.winning_score) &&
    isGameStatus(value.status)
  );
}

function isBall(value: unknown): boolean {
  return (
    isRecord(value) &&
    isNumber(value.x) &&
    isNumber(value.y) &&
    isNumber(value.vx) &&
    isNumber(value.vy) &&
    isNumber(value.radius) &&
    isNumber(value.min_speed) &&
    isNumber(value.max_speed)
  );
}

function isPaddle(value: unknown): boolean {
  return (
    isRecord(value) &&
    isNumber(value.x) &&
    isNumber(value.y) &&
    isNumber(value.width) &&
    isNumber(value.height) &&
    isNumber(value.speed)
  );
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isPaddleSide(value: unknown): value is PaddleSide {
  return value === "left" || value === "right";
}

function isGameStatus(value: unknown): value is GameStatus {
  return value === "waiting" || value === "running" || value === "game_over";
}
