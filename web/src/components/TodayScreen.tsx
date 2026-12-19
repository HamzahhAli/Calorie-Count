import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { SOURCE_LABELS, formatMinutes } from "../fitness";
import { formatDay, shiftDate, todayISO } from "../nutrition";
import type { Activity, DaySummary, FoodEntry, Workout } from "../types";
import AddFood from "./AddFood";
import AddWorkout from "./AddWorkout";
import CalorieRing from "./CalorieRing";
import EnergyCard from "./EnergyCard";
import FoodThumb from "./FoodThumb";
import GoalLine from "./GoalLine";

export default function TodayScreen({ onOpenSettings }: { onOpenSettings?: () => void }) {
  const [date, setDate] = useState(todayISO());
  const [entries, setEntries] = useState<FoodEntry[]>([]);
  const [workouts, setWorkouts] = useState<Workout[]>([]);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [summary, setSummary] = useState<DaySummary | null>(null);
  const [adding, setAdding] = useState<"food" | "workout" | null>(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  const load = useCallback(async () => {
    try {
      const [foods, dayWorkouts, daySummary] = await Promise.all([api.foods(date), api.workouts(date), api.summary(date)]);
      setEntries(foods);
      setWorkouts(dayWorkouts);
      setSummary(daySummary);
      setVersion((v) => v + 1);
      setError("");
    } catch (err) {
      setError((err as Error).message);
    }
  }, [date]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    api.activities().then(setActivities).catch(() => undefined);
  }, []);

  const removeFood = async (entry: FoodEntry) => {
    if (!window.confirm(`Remove ${entry.name}?`)) return;
    await api.deleteFood(entry.id).catch((err: Error) => setError(err.message));
    load();
  };

  const removeWorkout = async (workout: Workout) => {
    const label = workout.name || activityLabel(workout.activity);
    if (!window.confirm(`Remove ${label}?`)) return;
    await api.deleteWorkout(workout.id).catch((err: Error) => setError(err.message));
    load();
  };

  const editSteps = async () => {
    const answer = window.prompt("Steps for this day", String(summary?.steps ?? 0));
    if (answer === null) return;
    const steps = parseInt(answer, 10);
    if (!(steps >= 0)) return;
    await api.setSteps(date, steps).catch((err: Error) => setError(err.message));
    load();
  };

  const activityLabel = (id: string) => activities.find((a) => a.id === id)?.label ?? id;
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
        <section className="card stack">
          <div className="rings">
            <CalorieRing title="Food" value={summary.total_calories} goal={summary.daily_limit} mode="limit" />
            <CalorieRing title="Fitness" value={summary.total_burned} goal={summary.fitness_goal} mode="target" />
          </div>
          <div className="macros">
            <Stat label="Protein" value={`${Math.round(summary.total_protein)}g`} />
            <Stat label="Carbs" value={`${Math.round(summary.total_carbs)}g`} />
            <Stat label="Fat" value={`${Math.round(summary.total_fat)}g`} />
            <Stat label="Active" value={formatMinutes(summary.workout_minutes)} />
            <button className="stat-button" onClick={editSteps} aria-label="Edit steps">
              <Stat label="Steps" value={summary.steps.toLocaleString()} />
            </button>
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

      <EnergyCard date={date} refreshKey={version} onEditProfile={onOpenSettings} />

      <section className="card">
        <div className="row-between">
          <h2 className="eyebrow">Foods</h2>
          <button className="primary" onClick={() => setAdding("food")}>
            + Add food
          </button>
        </div>
        {entries.length === 0 ? (
          <p className="muted">Nothing logged {isToday ? "yet today" : "on this day"}.</p>
        ) : (
          <ul className="entries">
            {entries.map((entry) => (
              <li key={entry.id}>
                <FoodThumb name={entry.name} />
                <div className="entry-main">
                  <div className="entry-name">{entry.name}</div>
                  <div className="muted small">
                    {entry.serving_qty} × {entry.serving_unit} · P {entry.protein}g · C {entry.carbs}g · F {entry.fat}g
                  </div>
                </div>
                <div className="entry-right">
                  <strong>{Math.round(entry.calories)}</strong>
                  <span className="muted small">kcal</span>
                  <button className="icon" aria-label={`Remove ${entry.name}`} onClick={() => removeFood(entry)}>
                    ✕
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card">
        <div className="row-between">
          <h2 className="eyebrow">Workouts</h2>
          <button className="primary fitness" onClick={() => setAdding("workout")} disabled={activities.length === 0}>
            + Add workout
          </button>
        </div>
        {workouts.length === 0 ? (
          <p className="muted">No workouts {isToday ? "yet today" : "on this day"}. Log one, or connect a fitness app in Settings.</p>
        ) : (
          <ul className="entries">
            {workouts.map((workout) => (
              <li key={workout.id}>
                <div className="entry-main">
                  <div className="entry-name">
                    {workout.name || activityLabel(workout.activity)}
                    {workout.source !== "manual" && <span className="badge">{SOURCE_LABELS[workout.source]}</span>}
                  </div>
                  <div className="muted small">
                    {activityLabel(workout.activity)} · {formatMinutes(workout.duration_minutes)}
                    {workout.distance_km ? ` · ${workout.distance_km} km` : ""}
                  </div>
                </div>
                <div className="entry-right">
                  <strong className="burn">{Math.round(workout.calories)}</strong>
                  <span className="muted small">kcal</span>
                  <button
                    className="icon"
                    aria-label={`Remove ${workout.name || activityLabel(workout.activity)}`}
                    onClick={() => removeWorkout(workout)}
                  >
                    ✕
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {adding === "food" && (
        <AddFood
          date={date}
          onClose={() => setAdding(null)}
          onSaved={() => {
            setAdding(null);
            load();
          }}
        />
      )}
      {adding === "workout" && (
        <AddWorkout
          date={date}
          activities={activities}
          onClose={() => setAdding(null)}
          onSaved={() => {
            setAdding(null);
            load();
          }}
        />
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="macro">
      <span className="macro-value">{value}</span>
      <span className="muted small">{label}</span>
    </div>
  );
}
