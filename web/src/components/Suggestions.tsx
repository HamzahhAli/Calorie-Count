import { useState, type FormEvent } from "react";
import { api } from "../api";
import type { Suggestion, SuggestionResponse } from "../types";

interface Props {
  date: string;
  remaining: number;
  onAdded: () => void;
}

const MEALS = ["", "breakfast", "lunch", "dinner", "snack"];

/** Asks the AI what still fits in today's calories, and lets the user log a pick in one tap. */
export default function Suggestions({ date, remaining, onAdded }: Props) {
  const [preferences, setPreferences] = useState("");
  const [meal, setMeal] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<SuggestionResponse | null>(null);
  const [added, setAdded] = useState<Set<number>>(new Set());

  const ask = async (event: FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      setResult(await api.suggest(date, preferences.trim(), meal));
      setAdded(new Set());
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  const add = async (item: Suggestion, index: number) => {
    try {
      await api.addFood({
        date,
        name: item.brand ? `${item.name} (${item.brand})` : item.name,
        calories: item.calories,
        protein: item.protein,
        carbs: item.carbs,
        fat: item.fat,
        serving_qty: item.qty,
        serving_unit: item.unit,
        fdc_id: item.fdc_id,
      });
      setAdded((current) => new Set(current).add(index));
      onAdded();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <section className="card stack suggestions">
      <div className="row-between">
        <h2>What can I still eat?</h2>
        <span className="muted small">{Math.max(0, Math.round(remaining))} kcal left</span>
      </div>

      <form className="suggest-form" onSubmit={ask}>
        <input
          placeholder="Preferences (optional), e.g. vegetarian, high protein"
          value={preferences}
          maxLength={500}
          onChange={(e) => setPreferences(e.target.value)}
        />
        <select value={meal} onChange={(e) => setMeal(e.target.value)} aria-label="Meal">
          {MEALS.map((m) => (
            <option key={m} value={m}>
              {m ? m[0].toUpperCase() + m.slice(1) : "Any meal"}
            </option>
          ))}
        </select>
        <button className="primary" type="submit" disabled={loading}>
          {loading ? "Thinking…" : "Suggest"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {result && (
        <div className="stack">
          {result.summary && <p>{result.summary}</p>}
          {result.suggestions.length > 0 && (
            <>
              <ul className="entries">
                {result.suggestions.map((item, index) => (
                  <li key={`${item.fdc_id}-${index}`}>
                    <div>
                      <div className="entry-name">{item.name}</div>
                      <div className="muted small">
                        {item.qty} {item.unit} · P {item.protein}g · C {item.carbs}g · F {item.fat}g
                      </div>
                      {item.reason && <div className="small">{item.reason}</div>}
                    </div>
                    <div className="entry-right">
                      <strong>{Math.round(item.calories)}</strong>
                      <span className="muted small">kcal</span>
                      <button
                        className="link"
                        disabled={added.has(index)}
                        onClick={() => add(item, index)}
                        aria-label={`Log ${item.name}`}
                      >
                        {added.has(index) ? "Logged" : "+ Log"}
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
              <p className="muted small">
                Total {Math.round(result.total_calories)} kcal, leaving {Math.round(result.remaining_after)} kcal.
                Calories checked against USDA data.
              </p>
            </>
          )}
        </div>
      )}
    </section>
  );
}
