import { useCallback, useEffect, useRef, useState } from "react";

import { connectToRoom, sendClientMessage } from "../services/websocket";
import type { GameState, GameStatus } from "../types/game";
import type { RoomInformation } from "../types/room";
import type { ClientMessage, ConnectionStatus, ServerMessage } from "../types/websocket";

interface RoomSocketState {
  connectionStatus: ConnectionStatus;
  gameStatus: GameStatus;
  gameState: GameState | null;
  error: string | null;
  rematchPending: boolean;
}

const initialState: RoomSocketState = {
  connectionStatus: "disconnected",
  gameStatus: "waiting",
  gameState: null,
  error: null,
  rematchPending: false,
};

export function useRoomSocket(room: RoomInformation | null) {
  const socketRef = useRef<WebSocket | null>(null);
  const [state, setState] = useState<RoomSocketState>(initialState);

  useEffect(() => {
    if (!room) {
      setState(initialState);
      return;
    }

    let disposed = false;
    let retryTimer: number | undefined;
    let attempts = 0;
    let socket: WebSocket | null = null;
    setState({
      ...initialState,
      connectionStatus: "connecting",
      gameStatus: room.status,
    });

    const connect = () => {
      if (disposed) {
        return;
      }
      setState((current) => ({
        ...current,
        connectionStatus: attempts > 0 ? "reconnecting" : "connecting",
      }));
      socket = connectToRoom(room, {
        onOpen: () => {
          attempts = 0;
          setState((current) => ({
            ...current,
            connectionStatus: "connected",
            error: null,
          }));
        },
        onClose: (code) => {
          if (disposed || socketRef.current !== socket) {
            return;
          }
          socketRef.current = null;
          setState((current) => ({
            ...current,
            connectionStatus: "disconnected",
          }));
          if (code === 1000 || code === 1008) {
            return;
          }
          attempts += 1;
          const delay = Math.min(1000 * 2 ** (attempts - 1), 15000);
          setState((current) => ({
            ...current,
            connectionStatus: "reconnecting",
          }));
          retryTimer = window.setTimeout(connect, delay);
        },
        onError: () => {
          setState((current) => ({
            ...current,
            error: "Connection interrupted. Trying to reconnect…",
          }));
        },
        onMessage: (message) => {
          setState((current) => applyServerMessage(current, message));
        },
        onInvalidMessage: () => {
          setState((current) => ({
            ...current,
            error: "The server sent an unreadable message.",
          }));
        },
      });
      socketRef.current = socket;
    };

    connect();
    return () => {
      disposed = true;
      if (retryTimer !== undefined) {
        window.clearTimeout(retryTimer);
      }
      if (socketRef.current === socket) {
        socketRef.current = null;
      }
      socket?.close(1000, "Leaving room");
    };
  }, [room]);

  const send = useCallback((message: ClientMessage) => {
    const socket = socketRef.current;
    if (!socket || !sendClientMessage(socket, message)) {
      setState((current) => ({
        ...current,
        error: "Your connection is not ready yet. Please try again.",
      }));
    }
  }, []);

  const sendPaddleMove = useCallback(
    (direction: -1 | 0 | 1) => send({ type: "paddle_move", direction }),
    [send],
  );
  const requestRematch = useCallback(() => send({ type: "rematch" }), [send]);
  const clearError = useCallback(
    () => setState((current) => ({ ...current, error: null })),
    [],
  );

  return {
    ...state,
    sendPaddleMove,
    requestRematch,
    clearError,
  };
}

function applyServerMessage(
  current: RoomSocketState,
  message: ServerMessage,
): RoomSocketState {
  switch (message.type) {
    case "room_joined":
      return { ...current, gameStatus: message.status, error: null };
    case "waiting":
      if (message.reason === "rematch_vote") {
        return { ...current, rematchPending: true };
      }
      return { ...current, gameStatus: "waiting", rematchPending: false };
    case "game_started":
      return {
        ...current,
        gameStatus: message.state.status,
        gameState: message.state,
        error: null,
        rematchPending: false,
      };
    case "game_state":
      return {
        ...current,
        gameStatus: message.state.status,
        gameState: message.state,
        rematchPending: false,
      };
    case "game_over":
      return {
        ...current,
        gameStatus: "game_over",
        gameState: message.state,
        rematchPending: false,
      };
    case "player_disconnected":
      return {
        ...current,
        gameStatus:
          current.gameStatus === "game_over" ? "game_over" : "waiting",
        rematchPending: false,
        error: "Your opponent disconnected. Waiting for them to reconnect…",
      };
    case "error":
      return { ...current, error: message.message };
    case "pong":
      return current;
  }
}
