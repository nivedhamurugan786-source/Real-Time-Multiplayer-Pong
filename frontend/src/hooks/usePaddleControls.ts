import { useEffect, useRef } from "react";

export function usePaddleControls(
  enabled: boolean,
  onMove: (direction: -1 | 0 | 1) => void,
): void {
  const sendRef = useRef(onMove);
  useEffect(() => {
    sendRef.current = onMove;
  }, [onMove]);

  useEffect(() => {
    if (!enabled) {
      return;
    }

    const pressed = new Set<string>();
    const getDirection = (): -1 | 0 | 1 => {
      if (pressed.has("arrowup") || pressed.has("w")) {
        return -1;
      }
      if (pressed.has("arrowdown") || pressed.has("s")) {
        return 1;
      }
      return 0;
    };

    const onKeyDown = (event: KeyboardEvent) => {
      const key = event.key.toLowerCase();
      if (!["arrowup", "arrowdown", "w", "s"].includes(key)) {
        return;
      }
      event.preventDefault();
      pressed.add(key);
      const direction = getDirection();
      if (direction !== 0) {
        sendRef.current(direction);
      }
    };
    const onKeyUp = (event: KeyboardEvent) => {
      const key = event.key.toLowerCase();
      if (!["arrowup", "arrowdown", "w", "s"].includes(key)) {
        return;
      }
      pressed.delete(key);
    };
    const onBlur = () => pressed.clear();

    const interval = window.setInterval(() => {
      const direction = getDirection();
      if (direction !== 0) {
        sendRef.current(direction);
      }
    }, 1000 / 60);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onBlur);

    return () => {
      window.clearInterval(interval);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onBlur);
      pressed.clear();
    };
  }, [enabled]);
}
