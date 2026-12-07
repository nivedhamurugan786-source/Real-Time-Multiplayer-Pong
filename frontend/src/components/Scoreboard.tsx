import type { GameState, PaddleSide } from "../types/game";

function Scoreboard({
  state,
  localSide,
}: {
  state: GameState;
  localSide: PaddleSide;
}) {
  return (
    <div className="scoreboard" aria-label="Current score">
      <div className={`score-player ${localSide === "left" ? "score-player--local" : ""}`}>
        <span className="score-player-label">
          PLAYER 01 {localSide === "left" && <em>YOU</em>}
        </span>
        <strong>{state.left_score.toString().padStart(2, "0")}</strong>
      </div>
      <div className="score-middle">
        <span>FIRST TO</span>
        <strong>{state.winning_score}</strong>
      </div>
      <div className={`score-player score-player--right ${localSide === "right" ? "score-player--local" : ""}`}>
        <span className="score-player-label">
          PLAYER 02 {localSide === "right" && <em>YOU</em>}
        </span>
        <strong>{state.right_score.toString().padStart(2, "0")}</strong>
      </div>
    </div>
  );
}

export default Scoreboard;
