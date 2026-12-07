import AlertMessage from "./AlertMessage";
import Button from "./Button";
import ConnectionBadge from "./ConnectionBadge";
import type { GameState } from "../types/game";
import type { RoomInformation } from "../types/room";
import type { ConnectionStatus } from "../types/websocket";

interface GameOverScreenProps {
  room: RoomInformation;
  state: GameState;
  rematchPending: boolean;
  error: string | null;
  connectionStatus: ConnectionStatus;
  onRematch: () => void;
  onLeave: () => void;
  onDismissError: () => void;
}

function GameOverScreen({
  room,
  state,
  rematchPending,
  error,
  connectionStatus,
  onRematch,
  onLeave,
  onDismissError,
}: GameOverScreenProps) {
  const localScore = room.side === "left" ? state.left_score : state.right_score;
  const opponentScore = room.side === "left" ? state.right_score : state.left_score;
  const won = localScore > opponentScore;
  const winner = state.left_score > state.right_score ? "Player 01" : "Player 02";

  return (
    <section className="gameover-layout" aria-labelledby="gameover-title">
      <div className="gameover-card">
        <div className="gameover-topline">
          <span className="eyebrow"><span /> MATCH COMPLETE</span>
          <ConnectionBadge status={connectionStatus} />
        </div>
        <div className={`result-stamp ${won ? "result-stamp--win" : "result-stamp--loss"}`}>
          {won ? "WIN" : "GG"}
        </div>
        <h1 id="gameover-title">{winner} wins.</h1>
        <p className="gameover-copy">
          {won ? "That's you. Run it back?" : "Your opponent took the match."}
        </p>
        <div className="final-score">
          <div>
            <span>YOU</span>
            <strong>{localScore.toString().padStart(2, "0")}</strong>
          </div>
          <span className="final-score-divider">—</span>
          <div>
            <span>OPPONENT</span>
            <strong>{opponentScore.toString().padStart(2, "0")}</strong>
          </div>
        </div>
        {error && <AlertMessage message={error} onDismiss={onDismissError} />}
        <Button onClick={onRematch} disabled={rematchPending || connectionStatus !== "connected"}>
          {rematchPending ? "Waiting for opponent..." : "Play again"}
          {!rematchPending && <span className="button-arrow" aria-hidden="true">↗</span>}
        </Button>
        <Button variant="quiet" onClick={onLeave} className="gameover-leave">
          Back to home
        </Button>
      </div>
      <span className="gameover-decoration" aria-hidden="true">05</span>
    </section>
  );
}

export default GameOverScreen;
