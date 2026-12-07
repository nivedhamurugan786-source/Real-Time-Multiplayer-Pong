import { useEffect, useRef } from "react";

import type { GameState } from "../types/game";

function PongCanvas({ state }: { state: GameState }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) {
      return;
    }

    const draw = () => {
      const bounds = canvas.getBoundingClientRect();
      const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.round(bounds.width * pixelRatio));
      canvas.height = Math.max(1, Math.round(bounds.height * pixelRatio));
      context.setTransform(
        (canvas.width / state.width),
        0,
        0,
        (canvas.height / state.height),
        0,
        0,
      );

      context.fillStyle = "#0b151a";
      context.fillRect(0, 0, state.width, state.height);

      context.strokeStyle = "rgba(187, 211, 205, 0.18)";
      context.lineWidth = 2;
      context.setLineDash([12, 14]);
      context.beginPath();
      context.moveTo(state.width / 2, 0);
      context.lineTo(state.width / 2, state.height);
      context.stroke();
      context.setLineDash([]);

      context.fillStyle = "#b8c9c3";
      const paddles = [state.left_paddle, state.right_paddle];
      for (const paddle of paddles) {
        context.beginPath();
        context.roundRect(
          paddle.x,
          paddle.y - paddle.height / 2,
          paddle.width,
          paddle.height,
          6,
        );
        context.fill();
      }

      context.shadowColor = "#b9f36a";
      context.shadowBlur = 20;
      context.fillStyle = "#c8ff74";
      context.beginPath();
      context.arc(state.ball.x, state.ball.y, state.ball.radius, 0, Math.PI * 2);
      context.fill();
      context.shadowBlur = 0;
    };

    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [state]);

  return (
    <div className="canvas-frame">
      <canvas
        ref={canvasRef}
        className="pong-canvas"
        aria-label="Live Pong game. Use W and S or the up and down arrow keys to move."
        role="img"
      />
      <span className="canvas-corner canvas-corner--tl" />
      <span className="canvas-corner canvas-corner--tr" />
      <span className="canvas-corner canvas-corner--bl" />
      <span className="canvas-corner canvas-corner--br" />
    </div>
  );
}

export default PongCanvas;
