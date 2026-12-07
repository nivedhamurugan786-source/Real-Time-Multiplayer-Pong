import { useState } from "react";

import ConnectionBadge from "./components/ConnectionBadge";
import GameOverScreen from "./components/GameOverScreen";
import GameScreen from "./components/GameScreen";
import WaitingRoom from "./components/WaitingRoom";
import WelcomeScreen from "./components/WelcomeScreen";
import { useRoomSocket } from "./hooks/useRoomSocket";
import { createRoom, joinRoom } from "./services/api";
import type { RoomInformation } from "./types/room";

function App() {
  const [room, setRoom] = useState<RoomInformation | null>(null);
  const [busy, setBusy] = useState(false);
  const [pageError, setPageError] = useState<string | null>(null);
  const game = useRoomSocket(room);

  async function enterRoom(action: () => Promise<RoomInformation>) {
    setBusy(true);
    setPageError(null);
    try {
      setRoom(await action());
    } catch (error) {
      setPageError(
        error instanceof Error ? error.message : "Something went wrong. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  function leaveRoom() {
    setRoom(null);
    setPageError(null);
    game.clearError();
  }

  const appError = pageError ?? game.error;

  return (
    <div className="app-shell">
      <header className="topbar">
        <a
          className="brand"
          href="/"
          onClick={(event) => {
            event.preventDefault();
            leaveRoom();
          }}
          aria-label="Pong home"
        >
          <span className="brand-mark" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          <span>RALLY<span className="brand-period">.</span></span>
        </a>
        <div className="topbar-meta">
          <span className="server-label">
            <span className="server-dot" />
            SERVER AUTHORITATIVE
          </span>
          {room && <ConnectionBadge status={game.connectionStatus} />}
        </div>
      </header>

      <main className="main-content">
        {!room ? (
          <WelcomeScreen
            busy={busy}
            error={appError}
            onCreateRoom={() => enterRoom(createRoom)}
            onJoinRoom={(code) => enterRoom(() => joinRoom(code))}
            onDismissError={() => setPageError(null)}
          />
        ) : game.gameStatus === "game_over" && game.gameState ? (
          <GameOverScreen
            room={room}
            state={game.gameState}
            rematchPending={game.rematchPending}
            error={appError}
            connectionStatus={game.connectionStatus}
            onRematch={game.requestRematch}
            onLeave={leaveRoom}
            onDismissError={game.clearError}
          />
        ) : game.gameStatus === "running" && game.gameState ? (
          <GameScreen
            room={room}
            state={game.gameState}
            connectionStatus={game.connectionStatus}
            error={appError}
            onPaddleMove={game.sendPaddleMove}
            onLeave={leaveRoom}
            onDismissError={game.clearError}
          />
        ) : (
          <WaitingRoom
            room={room}
            connectionStatus={game.connectionStatus}
            opponentDisconnected={game.gameStatus === "waiting" && Boolean(game.gameState)}
            error={appError}
            onLeave={leaveRoom}
            onDismissError={game.clearError}
          />
        )}
      </main>

      <footer className="page-footer">
        <span>REAL-TIME MULTIPLAYER PONG</span>
        <span>BUILT FOR THE NEXT POINT</span>
      </footer>
    </div>
  );
}

export default App;
