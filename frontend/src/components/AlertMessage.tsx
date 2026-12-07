interface AlertMessageProps {
  message: string;
  onDismiss?: () => void;
}

function AlertMessage({ message, onDismiss }: AlertMessageProps) {
  return (
    <div className="alert-message" role="alert">
      <span className="alert-icon" aria-hidden="true">!</span>
      <p>{message}</p>
      {onDismiss && (
        <button
          className="alert-dismiss"
          onClick={onDismiss}
          type="button"
          aria-label="Dismiss error"
        >
          ×
        </button>
      )}
    </div>
  );
}

export default AlertMessage;
