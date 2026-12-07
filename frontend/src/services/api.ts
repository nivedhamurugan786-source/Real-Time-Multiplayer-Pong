import type { GameStatus } from "../types/game";
import type { RoomInformation } from "../types/room";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export async function createRoom(): Promise<RoomInformation> {
  return requestRoom("/rooms", { method: "POST" });
}

export async function joinRoom(roomCode: string): Promise<RoomInformation> {
  return requestRoom(`/rooms/${encodeURIComponent(roomCode)}/join`, {
    method: "POST",
  });
}

async function requestRoom(
  path: string,
  init: RequestInit,
): Promise<RoomInformation> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...init.headers },
    });
  } catch {
    throw new Error("Unable to reach the game server. Check your connection.");
  }

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      isRecord(body) && typeof body.detail === "string"
        ? body.detail
        : `The request failed (${response.status}).`;
    throw new Error(detail);
  }

  if (!isRoomInformation(body)) {
    throw new Error("The server returned an invalid room response.");
  }
  return body;
}

function isRoomInformation(value: unknown): value is RoomInformation {
  return (
    isRecord(value) &&
    typeof value.room_code === "string" &&
    typeof value.player_id === "string" &&
    typeof value.session_id === "string" &&
    (value.side === "left" || value.side === "right") &&
    isGameStatus(value.status) &&
    typeof value.waiting === "boolean"
  );
}

function isGameStatus(value: unknown): value is GameStatus {
  return value === "waiting" || value === "running" || value === "game_over";
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function getWebSocketUrl(): string {
  const url = new URL(API_BASE_URL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = `${url.pathname.replace(/\/+$/, "")}/ws`;
  return url.toString().replace(/\/$/, "");
}

export function getRoomWebSocketUrl(roomCode: string): string {
  return `${getWebSocketUrl()}/${encodeURIComponent(roomCode)}`;
}
