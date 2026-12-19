import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import type { User } from "../types";
import BodyStatsForm from "./BodyStatsForm";
import ConnectedApps from "./ConnectedApps";

interface Props {
  user: User;
  onSignOut: () => void;
  oauthNotice?: { connected?: string; error?: string } | null;
}

export default function SettingsScreen({ user, onSignOut, oauthNotice }: Props) {
  const [limit, setLimit] = useState("");
  const [fitnessGoal, setFitnessGoal] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getGoals()
      .then((data) => {
        setLimit(String(data.daily_limit));
        setFitnessGoal(String(data.fitness_goal));
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setMessage("");
    setError("");
    try {
      const data = await api.setGoals({ daily_limit: parseInt(limit, 10), fitness_goal: parseInt(fitnessGoal, 10) });
      setLimit(String(data.daily_limit));
      setFitnessGoal(String(data.fitness_goal));
      setMessage("Saved.");
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="stack">
      <form className="card stack" onSubmit={save}>
        <h2>Daily goals</h2>
        <label>
          Food: calories to eat per day (limit)
          <input type="number" inputMode="numeric" min="0" step="1" value={limit} onChange={(e) => setLimit(e.target.value)} required />
        </label>
        <label>
          Fitness: calories to burn from workouts per day
          <input
            type="number"
            inputMode="numeric"
            min="0"
            step="1"
            value={fitnessGoal}
            onChange={(e) => setFitnessGoal(e.target.value)}
            required
          />
        </label>
        {message && <p className="success">{message}</p>}
        {error && <p className="error">{error}</p>}
        <button className="primary">Save goals</button>
      </form>
      <BodyStatsForm onSuggestLimit={(value) => setLimit(String(value))} />
      <ConnectedApps notice={oauthNotice} />
      <section className="card stack">
        <h2>Account</h2>
        <p>
          Signed in as <strong>{user.username}</strong>
          {user.email && <span className="muted"> ({user.email})</span>}
        </p>
        <button onClick={onSignOut}>Sign out</button>
      </section>
    </div>
  );
}
