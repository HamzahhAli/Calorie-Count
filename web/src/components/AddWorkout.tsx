import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api } from "../api";
import { DEFAULT_WEIGHT_KG, estimateCalories } from "../fitness";
import type { Activity } from "../types";

interface Props {
  date: string;
  activities: Activity[];
  onClose: () => void;
  onSaved: () => void;
}

export default function AddWorkout({ date, activities, onClose, onSaved }: Props) {
  const [activityId, setActivityId] = useState(activities[0]?.id ?? "running");
  const [name, setName] = useState("");
  const [minutes, setMinutes] = useState("30");
  const [distance, setDistance] = useState("");
  const [calories, setCalories] = useState("");
  const [caloriesEdited, setCaloriesEdited] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const activity = useMemo(() => activities.find((a) => a.id === activityId), [activities, activityId]);
  const estimate = estimateCalories(activity, parseFloat(minutes), DEFAULT_WEIGHT_KG);

  // Keep the calorie box on the estimate until the user types their own number (e.g. from a watch).
  useEffect(() => {
    if (!caloriesEdited) setCalories(estimate ? String(estimate) : "");
  }, [estimate, caloriesEdited]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const duration = parseFloat(minutes);
    if (!(duration > 0)) {
      setError("Enter how many minutes you worked out.");
      return;
    }
    setSaving(true);
    setError("");
    const kcal = parseFloat(calories);
    const km = parseFloat(distance);
    try {
      await api.addWorkout({
        activity: activityId,
        name: name.trim() || activity?.label || "",
        duration_minutes: duration,
        // Without a number the server estimates from the user's own weight.
        ...(caloriesEdited && kcal >= 0 ? { calories: kcal } : {}),
        distance_km: km > 0 ? km : null,
        date,
      });
      onSaved();
    } catch (err) {
      setError((err as Error).message);
      setSaving(false);
    }
  };

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label="Add workout" onClick={(e) => e.stopPropagation()}>
        <div className="row-between">
          <h2>Add workout</h2>
          <button className="icon" aria-label="Close" onClick={onClose}>
            ✕
          </button>
        </div>
        <form className="stack" onSubmit={save}>
          <label>
            Activity
            <select value={activityId} onChange={(e) => setActivityId(e.target.value)}>
              {activities.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Name (optional)
            <input value={name} placeholder={activity?.label} onChange={(e) => setName(e.target.value)} />
          </label>
          <div className="grid3">
            <label>
              Minutes
              <input type="number" inputMode="decimal" min="0" step="any" value={minutes} onChange={(e) => setMinutes(e.target.value)} required />
            </label>
            <label>
              Distance (km)
              <input type="number" inputMode="decimal" min="0" step="any" placeholder="—" value={distance} onChange={(e) => setDistance(e.target.value)} />
            </label>
            <label>
              Calories
              <input
                type="number"
                inputMode="decimal"
                min="0"
                step="any"
                value={calories}
                onChange={(e) => {
                  setCalories(e.target.value);
                  setCaloriesEdited(e.target.value !== "");
                }}
              />
            </label>
          </div>
          <p className="muted small">
            {caloriesEdited
              ? "Using your number."
              : "Estimated from the activity and time. Type your watch's number to use that instead."}
          </p>
          {error && <p className="error">{error}</p>}
          <button className="primary" disabled={saving}>
            {saving ? "Saving…" : "Save"}
          </button>
        </form>
      </div>
    </div>
  );
}
