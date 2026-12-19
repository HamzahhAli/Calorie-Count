import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { formatDay, shiftDate, todayISO } from "../nutrition";
import type { DaySummary, FoodEntry } from "../types";
import AddFood from "./AddFood";
import CalorieRing from "./CalorieRing";
import GoalLine from "./GoalLine";

export default function TodayScreen() {
  const [date, setDate] = useState(todayISO());
  const [entries, setEntries] = useState<FoodEntry[]>([]);
  const [summary, setSummary] = useState<DaySummary | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [foods, daySummary] = await Promise.all([api.foods(date), api.summary(date)]);
      setEntries(foods);
      setSummary(daySummary);
      setError("");
    } catch (err) {
      setError((err as Error).message);
    }
  }, [date]);

  useEffect(() => {
    load();
  }, [load]);

  const remove = async (entry: FoodEntry) => {
    if (!window.confirm(`Remove ${entry.name}?`)) return;
    await api.deleteFood(entry.id).catch((err: Error) => setError(err.message));
    load();
  };

  const isToday = date === todayISO();

  return (
    <div className="stack">
      <div className="day-nav">
        <button aria-label="Previous day" onClick={() => setDate(shiftDate(date, -1))}>
          ‹
        </button>
        <input type="date" value={date} max={todayISO()} onChange={(e) => e.target.value && setDate(e.target.value)} />
        <strong>{formatDay(date)}</strong>
        <button aria-label="Next day" disabled={isToday} onClick={() => setDate(shiftDate(date, 1))}>
          ›
        </button>
      </div>

      {error && <p className="error">{error}</p>}

      {summary && (
        <section className="card summary">
          <CalorieRing eaten={summary.total_calories} limit={summary.daily_limit} />
          <div className="macros">
            <Macro label="Protein" value={summary.total_protein} />
            <Macro label="Carbs" value={summary.total_carbs} />
            <Macro label="Fat" value={summary.total_fat} />
          </div>
          <div className="goal-lines">
            <GoalLine label="Food" value={summary.total_calories} goal={summary.daily_limit} verb="eaten" />
            {summary.fitness_goal != null && summary.total_burned != null && (
              <GoalLine
                label="Fitness"
                value={summary.total_burned}
                goal={summary.fitness_goal}
                verb="burned"
                overIsGood
              />
            )}
          </div>
        </section>
      )}

      <section className="card">
        <div className="row-between">
          <h2>Foods</h2>
          <button className="primary" onClick={() => setAdding(true)}>
            + Add food
          </button>
        </div>
        {entries.length === 0 ? (
          <p className="muted">Nothing logged {isToday ? "yet today" : "on this day"}.</p>
        ) : (
          <ul className="entries">
            {entries.map((entry) => (
              <li key={entry.id}>
                <div>
                  <div className="entry-name">{entry.name}</div>
                  <div className="muted small">
                    {entry.serving_qty} × {entry.serving_unit} · P {entry.protein}g · C {entry.carbs}g · F {entry.fat}g
                  </div>
                </div>
                <div className="entry-right">
                  <strong>{Math.round(entry.calories)}</strong>
                  <span className="muted small">kcal</span>
                  <button className="icon" aria-label={`Remove ${entry.name}`} onClick={() => remove(entry)}>
                    ✕
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {adding && (
        <AddFood
          date={date}
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false);
            load();
          }}
        />
      )}
    </div>
  );
}

function Macro({ label, value }: { label: string; value: number }) {
  return (
    <div className="macro">
      <span className="macro-value">{Math.round(value)}g</span>
      <span className="muted small">{label}</span>
    </div>
  );
}
