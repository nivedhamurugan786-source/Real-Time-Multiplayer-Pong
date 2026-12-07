import { usePaddleControls } from "../hooks/usePaddleControls";
import type { GameState } from "../types/game";
import type { RoomInformation } from "../types/room";
import type { ConnectionStatus } from "../types/websocket";
import AlertMessage from "./AlertMessage";
import Button from "./Button";
import ConnectionBadge from "./ConnectionBadge";
import PongCanvas from "./PongCanvas";
import Scoreboard from "./Scoreboard";

interface GameScreenProps {
  room: RoomInformation;
  state: GameState;
  connectionStatus: ConnectionStatus;
  error: string | null;
  onPaddleMove: (direction: -1 | 0 | 1) => void;
  onLeave: () => void;
  onDismissError: () => void;
}

function GameScreen({
  room,
  state,
  connectionStatus,
  error,
  onPaddleMove,
  onLeave,
  onDismissError,
}: GameScreenProps) {
  usePaddleControls(connectionStatus === "connected", onPaddleMove);

  return (
    <section className="game-layout" aria-labelledby="game-title">
      <div className="game-heading">
        <div>
          <span className="eyebrow"><span /> LIVE MATCH</span>
          <h1 id="game-title">Stay in the rally.</h1>
        </div>
        <div className="game-heading-actions">
          <span className="match-code">ROOM <strong>{room.room_code}</strong></span>
          <ConnectionBadge status={connectionStatus} />
          <Button variant="quiet" onClick={onLeave} className="compact-leave">
            Leave
          </Button>
        </div>
      </div>
      {error && <AlertMessage message={error} onDismiss={onDismissError} />}
      <Scoreboard state={state} localSide={room.side} />
      <PongCanvas state={state} />
      <div className="game-footer">
        <div className="keyboard-hint">
          <span className="keycap">W</span>
          <span className="keycap">S</span>
          <span>or</span>
          <span className="keycap">↑</span>
          <span className="keycap">↓</span>
          <span>TO MOVE</span>
        </div>
        <span className="authoritative-note">
          <span className="server-dot" />
          SERVER-SIMULATED · 60 TICKS / SEC
        </span>
      </div>
      {connectionStatus !== "connected" && (
        <div className="connection-overlay" role="status">
          <span className="waiting-pulse" />
          {connectionStatus === "reconnecting"
            ? "Reconnecting to your match…"
            : "Connection interrupted"}
        </div>
      )}
    </section>
  );
}

export default GameScreen;
