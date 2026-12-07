import type { ConnectionStatus } from "../types/websocket";

const labels: Record<ConnectionStatus, string> = {
  connecting: "Connecting",
  connected: "Connected",
  reconnecting: "Reconnecting",
  disconnected: "Disconnected",
};

function ConnectionBadge({ status }: { status: ConnectionStatus }) {
  return (
    <span className={`connection-badge connection-badge--${status}`} role="status">
      <span className="connection-dot" />
      {labels[status]}
    </span>
  );
}

export default ConnectionBadge;
