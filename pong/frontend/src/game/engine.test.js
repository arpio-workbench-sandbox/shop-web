import test from "node:test";
import assert from "node:assert/strict";
import {
  createGame, step, serve, WIDTH, HEIGHT, PADDLE_H, PADDLE_MARGIN, PADDLE_W, BALL_R,
  BALL_START_SPEED, BALL_MAX_SPEED, LIVES,
} from "./engine.js";

const fixed = () => 0.5; // deterministic serve straight across

test("serve starts at centre with the starting speed", () => {
  const b = serve(1, fixed);
  assert.equal(b.x, WIDTH / 2);
  assert.equal(b.y, HEIGHT / 2);
  assert.ok(Math.abs(Math.hypot(b.vx, b.vy) - BALL_START_SPEED) < 1e-9);
  assert.ok(b.vx > 0);
});

test("ball bounces off the top wall", () => {
  const g = { ...createGame(fixed), ball: { x: 400, y: BALL_R + 1, vx: 0, vy: -300 } };
  const n = step(g, 0.05, {}, fixed);
  assert.ok(n.ball.vy > 0);
  assert.ok(n.ball.y >= BALL_R);
});

test("player paddle returns the ball and speeds it up", () => {
  const face = PADDLE_MARGIN + PADDLE_W;
  const g = {
    ...createGame(fixed),
    playerY: 200,
    ball: { x: face + BALL_R + 2, y: 200 + PADDLE_H / 2, vx: -400, vy: 0 },
  };
  const n = step(g, 0.02, { targetY: 200 + PADDLE_H / 2 }, fixed);
  assert.ok(n.ball.vx > 0, "ball should head back right");
  assert.ok(Math.hypot(n.ball.vx, n.ball.vy) > 400);
});

test("a max-speed ball cannot tunnel through a paddle on a slow (30fps) frame", () => {
  // Regression: collision used to test only the ball's end position, so a ball moving
  // ~37px per frame skipped over the paddle's 20px hit zone about half the time.
  const face = PADDLE_MARGIN + PADDLE_W;
  const centre = 200 + PADDLE_H / 2;
  for (let offset = 0; offset < 40; offset++) {
    const g = {
      ...createGame(fixed),
      playerY: 200,
      ball: { x: face + BALL_R + 2 + offset, y: centre, vx: -BALL_MAX_SPEED, vy: 0 },
    };
    let s = g;
    for (let i = 0; i < 3 && s.ball.vx < 0; i++) s = step(s, 1 / 30, { targetY: centre }, fixed);
    assert.equal(s.cpuScore, 0, `ball tunnelled through the paddle (start offset ${offset}px)`);
    assert.ok(s.ball.vx > 0, "ball should be returned");
  }
});

test("a fast ball that crosses the CPU paddle face is returned at the crossing height", () => {
  const face = WIDTH - PADDLE_MARGIN - PADDLE_W;
  // Starts above the paddle and descends into it while crossing the face.
  const g = {
    ...createGame(fixed),
    cpuY: 300,
    ball: { x: face - BALL_R - 10, y: 300, vx: 1000, vy: 300 },
  };
  const n = step(g, 1 / 30, {}, fixed);
  assert.ok(n.ball.vx < 0, "CPU should return the ball");
  assert.equal(n.ball.x, face - BALL_R);
});

test("a ball that passes the paddle end is still missed", () => {
  const face = PADDLE_MARGIN + PADDLE_W;
  const g = {
    ...createGame(fixed),
    playerY: 0,
    ball: { x: face + BALL_R + 5, y: HEIGHT - 20, vx: -BALL_MAX_SPEED, vy: 0 },
  };
  let s = g;
  for (let i = 0; i < 5 && s.cpuScore === 0; i++) s = step(s, 1 / 30, { targetY: 0 }, fixed);
  assert.equal(s.cpuScore, 1);
});

test("missing the ball gives the CPU a point; LIVES misses end the game", () => {
  let g = createGame(fixed);
  for (let i = 0; i < LIVES; i++) {
    g = { ...g, playerY: 0, ball: { x: 1, y: HEIGHT - 20, vx: -500, vy: 0 } };
    g = step(g, 0.05, { targetY: 0 }, fixed);
  }
  assert.equal(g.cpuScore, LIVES);
  assert.equal(g.over, true);
  assert.equal(step(g, 1, {}, fixed), g, "finished game is frozen");
});

test("getting past the CPU scores for the player", () => {
  const g = { ...createGame(fixed), cpuY: 0, ball: { x: WIDTH - 1, y: HEIGHT - 20, vx: 500, vy: 0 } };
  const n = step(g, 0.05, {}, fixed);
  assert.equal(n.score, 1);
  assert.equal(n.over, false);
  assert.ok(n.ball.vx < 0, "re-serve toward the player");
});

test("keyboard moves the player paddle and clamps to the court", () => {
  const g = { ...createGame(fixed), playerY: 5 };
  const up = step(g, 1, { up: true }, fixed);
  assert.equal(up.playerY, 0);
  const down = step(g, 10, { down: true }, fixed);
  assert.equal(down.playerY, HEIGHT - PADDLE_H);
});

test("step does not mutate its input", () => {
  const g = createGame(fixed);
  const snapshot = structuredClone(g);
  step(g, 0.1, { down: true }, fixed);
  assert.deepEqual(g, snapshot);
});
