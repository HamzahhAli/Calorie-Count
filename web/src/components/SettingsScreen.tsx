import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import type { User } from "../types";
import BodyStatsForm from "./BodyStatsForm";

interface Props {
  user: User;
  onSignOut: () => void;
}

export default function SettingsScreen({ user, onSignOut }: Props) {
  const [limit, setLimit] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getLimit()
      .then((data) => setLimit(String(data.daily_limit)))
      .catch((err: Error) => setError(err.message));
  }, []);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setMessage("");
    setError("");
    try {
      const data = await api.setLimit(parseInt(limit, 10));
      setLimit(String(data.daily_limit));
      setMessage("Saved.");
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="stack">
      <form className="card stack" onSubmit={save}>
        <h2>Daily calorie limit</h2>
        <label>
          Calories per day
          <input type="number" inputMode="numeric" min="0" step="1" value={limit} onChange={(e) => setLimit(e.target.value)} required />
        </label>
        {message && <p className="success">{message}</p>}
        {error && <p className="error">{error}</p>}
        <button className="primary">Save limit</button>
      </form>
      <BodyStatsForm onSuggestLimit={(value) => setLimit(String(value))} />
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
