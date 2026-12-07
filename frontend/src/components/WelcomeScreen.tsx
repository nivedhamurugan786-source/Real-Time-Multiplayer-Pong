import { useState, type FormEvent } from "react";

import AlertMessage from "./AlertMessage";
import Button from "./Button";

interface WelcomeScreenProps {
  busy: boolean;
  error: string | null;
  onCreateRoom: () => void;
  onJoinRoom: (roomCode: string) => void;
  onDismissError: () => void;
}

function WelcomeScreen({
  busy,
  error,
  onCreateRoom,
  onJoinRoom,
  onDismissError,
}: WelcomeScreenProps) {
  const [roomCode, setRoomCode] = useState("");

  function submitJoin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = roomCode.trim().toUpperCase();
    if (!/^[A-Z0-9]{6}$/.test(normalized)) {
      return;
    }
    onJoinRoom(normalized);
  }

  const canJoin = /^[A-Z0-9]{6}$/.test(roomCode.trim());

  return (
    <section className="welcome-layout" aria-labelledby="welcome-title">
      <div className="welcome-copy">
        <div className="eyebrow"><span /> REAL-TIME. TWO PLAYERS. ONE WINNER.</div>
        <h1 id="welcome-title">
          Keep your
          <br />
          <span>eye on</span> the ball.
        </h1>
        <p className="welcome-description">
          Classic Pong, head-to-head. Invite a friend, take your side, and play
          to five.
        </p>

        <div className="welcome-actions">
          <Button onClick={onCreateRoom} disabled={busy}>
            {busy ? "Setting up..." : "Create a room"}
            <span className="button-arrow" aria-hidden="true">↗</span>
          </Button>

          <div className="join-divider"><span>OR JOIN A MATCH</span></div>
          <form className="join-form" onSubmit={submitJoin}>
            <label htmlFor="room-code">Room code</label>
            <div className="join-controls">
              <input
                id="room-code"
                name="room-code"
                autoComplete="off"
                autoCapitalize="characters"
                maxLength={6}
                placeholder="E.G. 7K2Q9M"
                value={roomCode}
                onChange={(event) =>
                  setRoomCode(event.target.value.replace(/[^a-z0-9]/gi, "").slice(0, 6))
                }
                aria-describedby="room-code-hint"
              />
              <Button
                variant="secondary"
                type="submit"
                disabled={!canJoin || busy}
                aria-label="Join room"
              >
                Join <span aria-hidden="true">→</span>
              </Button>
            </div>
            <span id="room-code-hint" className="input-hint">
              Enter the six-character code from your opponent.
            </span>
          </form>
        </div>
        {error && <AlertMessage message={error} onDismiss={onDismissError} />}
      </div>

      <div className="welcome-art" aria-hidden="true">
        <div className="art-topline">
          <span>MATCH 001</span>
          <span>FIRST TO 5</span>
        </div>
        <div className="art-court">
          <div className="court-center-line" />
          <div className="court-paddle court-paddle--left" />
          <div className="court-paddle court-paddle--right" />
          <div className="court-ball" />
          <span className="court-score court-score--left">00</span>
          <span className="court-score court-score--right">00</span>
        </div>
        <div className="art-bottomline">
          <span>PLAYER 01</span>
          <span>READY WHEN YOU ARE</span>
        </div>
        <div className="art-orbit art-orbit--one" />
        <div className="art-orbit art-orbit--two" />
      </div>
    </section>
  );
}

export default WelcomeScreen;
