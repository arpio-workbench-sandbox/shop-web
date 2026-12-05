import { useEffect, useRef, useState } from "react";
import {
  createGame, step, WIDTH, HEIGHT, PADDLE_W, PADDLE_H, PADDLE_MARGIN, BALL_R, LIVES,
} from "./game/engine.js";

const MAX_DT = 1 / 30; // avoid tunnelling after a tab is backgrounded

function draw(ctx, g) {
  ctx.fillStyle = "#0b0f19";
  ctx.fillRect(0, 0, WIDTH, HEIGHT);
  ctx.strokeStyle = "#334";
  ctx.setLineDash([10, 14]);
  ctx.beginPath();
  ctx.moveTo(WIDTH / 2, 0);
  ctx.lineTo(WIDTH / 2, HEIGHT);
  ctx.stroke();
  ctx.setLineDash([]);

  ctx.fillStyle = "#e8ecf4";
  ctx.fillRect(PADDLE_MARGIN, g.playerY, PADDLE_W, PADDLE_H);
  ctx.fillRect(WIDTH - PADDLE_MARGIN - PADDLE_W, g.cpuY, PADDLE_W, PADDLE_H);
  ctx.beginPath();
  ctx.arc(g.ball.x, g.ball.y, BALL_R, 0, Math.PI * 2);
  ctx.fill();

  ctx.font = "bold 40px monospace";
  ctx.textAlign = "center";
  ctx.fillText(String(g.score), WIDTH / 2 - 60, 56);
  ctx.fillText(String(g.cpuScore), WIDTH / 2 + 60, 56);
}

/** Runs one game. onGameOver(score) fires once, when the CPU reaches LIVES points. */
export default function PongGame({ onGameOver }) {
  const canvasRef = useRef(null);
  const [paused, setPaused] = useState(false);
  const pausedRef = useRef(false);
  pausedRef.current = paused;

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    const input = { up: false, down: false, targetY: undefined };
    let game = createGame();
    let last = performance.now();
    let raf;
    let finished = false;

    const keys = (down) => (e) => {
      if (e.key === "ArrowUp" || e.key === "w" || e.key === "W") input.up = down;
      else if (e.key === "ArrowDown" || e.key === "s" || e.key === "S") input.down = down;
      else if (down && (e.key === " " || e.key === "p" || e.key === "P")) setPaused((p) => !p);
      else return;
      input.targetY = undefined; // keyboard takes over from the mouse
      e.preventDefault();
    };
    const onKeyDown = keys(true);
    const onKeyUp = keys(false);
    const onPointer = (e) => {
      const rect = canvas.getBoundingClientRect();
      input.targetY = ((e.clientY - rect.top) / rect.height) * HEIGHT;
    };

    const frame = (now) => {
      const dt = Math.min((now - last) / 1000, MAX_DT);
      last = now;
      if (!pausedRef.current) game = step(game, dt, input);
      draw(ctx, game);
      if (game.over && !finished) {
        finished = true;
        onGameOver(game.score);
        return;
      }
      raf = requestAnimationFrame(frame);
    };

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    canvas.addEventListener("pointermove", onPointer);
    raf = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      canvas.removeEventListener("pointermove", onPointer);
    };
  }, [onGameOver]);

  return (
    <div className="game">
      <canvas ref={canvasRef} width={WIDTH} height={HEIGHT} className="court" />
      <p className="hint">
        Move with the mouse, W/S, or ↑/↓. Space pauses. The game ends when the CPU scores {LIVES}.
        {paused && <strong> Paused</strong>}
      </p>
    </div>
  );
}
