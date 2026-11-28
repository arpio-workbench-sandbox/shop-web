import { useCallback, useEffect, useState } from "react";
import PongGame from "./PongGame.jsx";
import Leaderboard from "./Leaderboard.jsx";
import { fetchLeaderboard, submitScore } from "./api.js";

// localStorage can throw (blocked storage, some private modes); remembering the name is optional.
const NAME_KEY = "pong-name";
function loadName() {
  try {
    return localStorage.getItem(NAME_KEY) ?? "";
  } catch {
    return "";
  }
}
function rememberName(name) {
  try {
    localStorage.setItem(NAME_KEY, name);
  } catch {
    /* ignore */
  }
}

export default function App() {
  const [phase, setPhase] = useState("menu"); // menu | playing | over
  const [gameId, setGameId] = useState(0);
  const [finalScore, setFinalScore] = useState(0);
  const [name, setName] = useState(loadName);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(null);
  const [scores, setScores] = useState(null);
  const [boardError, setBoardError] = useState(null);
  const [saveError, setSaveError] = useState(null);

  const refresh = useCallback(() => {
    fetchLeaderboard()
      .then((s) => { setScores(s); setBoardError(null); })
      .catch((e) => setBoardError(e.message));
  }, []);
  useEffect(refresh, [refresh]);

  const start = () => {
    setSaved(null);
    setSaveError(null);
    setGameId((n) => n + 1);
    setPhase("playing");
  };

  const onGameOver = useCallback((score) => {
    setFinalScore(score);
    setPhase("over");
  }, []);

  const save = async (e) => {
    e.preventDefault();
    const player = name.trim();
    if (!player) return;
    setSaving(true);
    setSaveError(null);
    try {
      rememberName(player);
      setSaved(await submitScore(player, finalScore));
      refresh();
    } catch (err) {
      setSaveError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <main>
      <h1>PONG</h1>
      <div className="layout">
        <div>
          {phase === "playing" && <PongGame key={gameId} onGameOver={onGameOver} />}
          {phase === "menu" && (
            <div className="panel">
              <p>Beat the CPU. Each point you win scores 1, and the ball speeds up on every hit.</p>
              <button onClick={start} autoFocus>Start game</button>
            </div>
          )}
          {phase === "over" && (
            <div className="panel">
              <h2>Game over: you scored {finalScore}</h2>
              {saved ? (
                <p>Saved! Look for yourself on the leaderboard.</p>
              ) : (
                <form onSubmit={save}>
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    maxLength={20}
                    placeholder="Your name"
                    aria-label="Your name"
                    autoFocus
                  />
                  <button type="submit" disabled={saving || !name.trim()}>
                    {saving ? "Saving…" : "Save score"}
                  </button>
                </form>
              )}
              {saveError && <p className="error">{saveError}</p>}
              <button onClick={start}>Play again</button>
            </div>
          )}
        </div>
        <Leaderboard scores={scores} error={boardError} highlight={saved?.created_at} />
      </div>
    </main>
  );
}
