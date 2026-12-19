import { useEffect, useState } from "react";
import { api } from "../api";
import { formatDay, todayISO } from "../nutrition";
import type { DaySummary } from "../types";
import NetBalanceSummary from "./NetBalanceSummary";

const RANGES = [7, 14, 30];

export default function HistoryScreen() {
  const [days, setDays] = useState(7);
  const [history, setHistory] = useState<DaySummary[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .history(days, todayISO())
      .then((data) => {
        setHistory(data);
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  }, [days]);

  const logged = history.filter((d) => d.entry_count > 0);
  const average = logged.length ? Math.round(logged.reduce((sum, d) => sum + d.total_calories, 0) / logged.length) : 0;
  const active = history.filter((d) => d.workout_count > 0);
  const burned = Math.round(history.reduce((sum, d) => sum + d.total_burned, 0));
  const goalDays = history.filter((d) => d.fitness_goal > 0 && d.total_burned >= d.fitness_goal).length;
  // Leave headroom so the limit marker never sits on the right edge.
  const peak = 1.15 * Math.max(1, ...history.map((d) => Math.max(d.total_calories, d.daily_limit)));

  return (
    <div className="stack">
      <div className="row-between">
        <h2>History</h2>
        <div className="segmented">
          {RANGES.map((range) => (
            <button key={range} className={range === days ? "active" : ""} onClick={() => setDays(range)}>
              {range}d
            </button>
          ))}
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      <NetBalanceSummary days={days} />
      <section className="card">
        <p className="muted">
          {logged.length
            ? `Average ${average} kcal on ${logged.length} logged day${logged.length === 1 ? "" : "s"}.`
            : "No foods logged in this period."}
        </p>
        <p className="muted">
          {active.length
            ? `Burned ${burned} kcal over ${active.length} workout day${active.length === 1 ? "" : "s"}, hit your fitness goal on ${goalDays}.`
            : "No workouts in this period."}
        </p>
        <ul className="history">
          {history.map((day) => (
            <li key={day.date}>
              <span className="history-day">{formatDay(day.date)}</span>
              <span className="bar-track">
                <span
                  className={day.total_calories > day.daily_limit ? "bar over" : "bar"}
                  style={{ width: `${(day.total_calories / peak) * 100}%` }}
                />
                <span className="bar-limit" style={{ left: `${(day.daily_limit / peak) * 100}%` }} />
              </span>
              <span className="history-kcal">{Math.round(day.total_calories)}</span>
              <span className="history-kcal burn" title="Burned from workouts">
                {day.total_burned ? `−${Math.round(day.total_burned)}` : ""}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
