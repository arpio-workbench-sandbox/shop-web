export async function fetchLeaderboard() {
  const res = await fetch("/api/leaderboard");
  if (!res.ok) throw new Error(`Leaderboard request failed (${res.status})`);
  return (await res.json()).scores;
}

export async function submitScore(player, score) {
  const res = await fetch("/api/scores", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ player, score }),
  });
  if (!res.ok) throw new Error(`Could not save score (${res.status})`);
  return res.json();
}
