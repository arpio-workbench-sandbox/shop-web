export default function Leaderboard({ scores, error, highlight }) {
  return (
    <section className="leaderboard">
      <h2>Top 10 · last 7 days</h2>
      {error && <p className="error">{error}</p>}
      {!error && scores === null && <p>Loading…</p>}
      {scores && scores.length === 0 && <p>No scores yet this week. Be the first!</p>}
      {scores && scores.length > 0 && (
        <ol>
          {scores.map((s) => (
            <li key={`${s.created_at}-${s.player}`} className={s.created_at === highlight ? "mine" : ""}>
              <span className="name">{s.player}</span>
              <span className="score">{s.score}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
