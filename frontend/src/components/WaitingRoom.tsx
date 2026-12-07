import { useState } from "react";

import AlertMessage from "./AlertMessage";
import Button from "./Button";
import ConnectionBadge from "./ConnectionBadge";
import type { RoomInformation } from "../types/room";
import type { ConnectionStatus } from "../types/websocket";

interface WaitingRoomProps {
  room: RoomInformation;
  connectionStatus: ConnectionStatus;
  opponentDisconnected: boolean;
  error: string | null;
  onLeave: () => void;
  onDismissError: () => void;
}

function WaitingRoom({
  room,
  connectionStatus,
  opponentDisconnected,
  error,
  onLeave,
  onDismissError,
}: WaitingRoomProps) {
  const [copied, setCopied] = useState(false);

  async function copyRoomCode() {
    try {
      await navigator.clipboard.writeText(room.room_code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <section className="waiting-layout" aria-labelledby="waiting-title">
      <div className="waiting-panel">
        <div className="waiting-panel-header">
          <span className="eyebrow"><span /> ROOM LOBBY</span>
          <ConnectionBadge status={connectionStatus} />
        </div>

        <div className="waiting-icon" aria-hidden="true">
          <span className="waiting-paddle waiting-paddle--left" />
          <span className="waiting-divider" />
          <span className="waiting-paddle waiting-paddle--right" />
          <span className="waiting-ball" />
        </div>

        <h1 id="waiting-title">
          {opponentDisconnected ? "The rally will resume." : "Your court is ready."}
        </h1>
        <p className="waiting-copy">
          {opponentDisconnected
            ? "Your opponent lost connection. Their seat is saved while they reconnect."
            : "Send your room code to a friend. The match starts as soon as they join."}
        </p>

        <div className="room-code-card">
          <span className="room-code-label">ROOM CODE</span>
          <div className="room-code-row">
            <strong>{room.room_code}</strong>
            <Button
              variant="quiet"
              onClick={copyRoomCode}
              className="copy-button"
              aria-label="Copy room code"
            >
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
        </div>

        <div className="waiting-indicator" role="status">
          <span className="waiting-pulse" />
          {connectionStatus === "connected"
            ? "Waiting for opponent"
            : connectionStatus === "reconnecting"
              ? "Restoring your connection"
              : "Connecting to the game server"}
        </div>

        {error && <AlertMessage message={error} onDismiss={onDismissError} />}
        <Button variant="quiet" onClick={onLeave} className="leave-button">
          Leave room
        </Button>
      </div>
      <aside className="waiting-aside">
        <span className="aside-index">01 / 02</span>
        <h2>One more player makes a match.</h2>
        <p>They can join from any browser with your room code.</p>
        <div className="mini-court" aria-hidden="true">
          <span className="mini-paddle mini-paddle--left" />
          <span className="mini-paddle mini-paddle--right" />
          <span className="mini-ball" />
          <span className="mini-center-line" />
        </div>
        <span className="aside-caption">FIRST TO FIVE · NO ADVANTAGE</span>
      </aside>
    </section>
  );
}

export default WaitingRoom;
