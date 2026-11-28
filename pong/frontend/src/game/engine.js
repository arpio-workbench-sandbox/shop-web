// Pure Pong simulation: no DOM, no React, so it can be unit tested with node --test.
//
// Rules: you (left paddle) play the CPU (right paddle). Each point you win is +1
// score, and the ball gets faster each time a paddle hits it. The game ends when the CPU has
// scored LIVES points; your final score goes on the leaderboard.

export const WIDTH = 800;
export const HEIGHT = 500;
export const PADDLE_W = 12;
export const PADDLE_H = 90;
export const PADDLE_MARGIN = 24;
export const BALL_R = 8;
export const PLAYER_SPEED = 480; // px/s with keyboard
export const CPU_SPEED = 330; // px/s, deliberately beatable
export const BALL_START_SPEED = 360;
export const BALL_SPEEDUP = 1.05; // per paddle hit
export const BALL_MAX_SPEED = 1100;
export const MAX_BOUNCE_ANGLE = Math.PI / 3; // 60 degrees
export const LIVES = 3;

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

export function serve(direction = 1, rand = Math.random) {
  const angle = (rand() - 0.5) * (Math.PI / 3); // within ±30 degrees
  return {
    x: WIDTH / 2,
    y: HEIGHT / 2,
    vx: Math.cos(angle) * BALL_START_SPEED * direction,
    vy: Math.sin(angle) * BALL_START_SPEED,
  };
}

export function createGame(rand = Math.random) {
  return {
    playerY: (HEIGHT - PADDLE_H) / 2,
    cpuY: (HEIGHT - PADDLE_H) / 2,
    ball: serve(rand() < 0.5 ? -1 : 1, rand),
    score: 0,
    cpuScore: 0,
    over: false,
  };
}

// Reflect the ball off a paddle. Where it hits decides the outgoing angle (classic Pong feel).
function bounce(ball, paddleY, direction) {
  const rel = clamp((ball.y - (paddleY + PADDLE_H / 2)) / (PADDLE_H / 2), -1, 1);
  const angle = rel * MAX_BOUNCE_ANGLE;
  const speed = Math.min(Math.hypot(ball.vx, ball.vy) * BALL_SPEEDUP, BALL_MAX_SPEED);
  ball.vx = Math.cos(angle) * speed * direction;
  ball.vy = Math.sin(angle) * speed;
}

/**
 * Advance the game by dt seconds.
 * input: { up: bool, down: bool, targetY?: number }, where targetY (a pointer position) wins over keys.
 * Returns a new state object; the input state is not mutated.
 */
export function step(prev, dt, input = {}, rand = Math.random) {
  if (prev.over) return prev;
  const s = { ...prev, ball: { ...prev.ball } };
  const maxY = HEIGHT - PADDLE_H;

  // Player paddle
  if (typeof input.targetY === "number") {
    s.playerY = clamp(input.targetY - PADDLE_H / 2, 0, maxY);
  } else {
    const dir = (input.down ? 1 : 0) - (input.up ? 1 : 0);
    s.playerY = clamp(s.playerY + dir * PLAYER_SPEED * dt, 0, maxY);
  }

  // CPU paddle tracks the ball only while it is heading toward the CPU
  const cpuCenter = s.cpuY + PADDLE_H / 2;
  const target = s.ball.vx > 0 ? s.ball.y : HEIGHT / 2;
  const delta = clamp(target - cpuCenter, -CPU_SPEED * dt, CPU_SPEED * dt);
  s.cpuY = clamp(s.cpuY + delta, 0, maxY);

  // Ball
  const b = s.ball;
  b.x += b.vx * dt;
  b.y += b.vy * dt;

  if (b.y - BALL_R < 0) {
    b.y = BALL_R;
    b.vy = Math.abs(b.vy);
  } else if (b.y + BALL_R > HEIGHT) {
    b.y = HEIGHT - BALL_R;
    b.vy = -Math.abs(b.vy);
  }

  const playerFace = PADDLE_MARGIN + PADDLE_W;
  const cpuFace = WIDTH - PADDLE_MARGIN - PADDLE_W;
  const overlaps = (py) => b.y + BALL_R >= py && b.y - BALL_R <= py + PADDLE_H;

  if (b.vx < 0 && b.x - BALL_R <= playerFace && b.x - BALL_R >= PADDLE_MARGIN - BALL_R && overlaps(s.playerY)) {
    b.x = playerFace + BALL_R;
    bounce(b, s.playerY, 1);
  } else if (b.vx > 0 && b.x + BALL_R >= cpuFace && b.x + BALL_R <= WIDTH - PADDLE_MARGIN + BALL_R && overlaps(s.cpuY)) {
    b.x = cpuFace - BALL_R;
    bounce(b, s.cpuY, -1);
  }

  // Points
  if (b.x + BALL_R < 0) {
    s.cpuScore += 1;
    s.over = s.cpuScore >= LIVES;
    s.ball = serve(1, rand); // serve toward the CPU after the player loses a point
  } else if (b.x - BALL_R > WIDTH) {
    s.score += 1;
    s.ball = serve(-1, rand);
  }
  return s;
}
