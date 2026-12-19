import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { ACTIVITY_LABELS, cmToFeetInches, feetInchesToCm, getImperial, kgToLb, lbToKg, setImperial } from "../body";
import type { ActivityLevel, BodyProfile, Sex } from "../types";

interface Props {
  /** Called when the user wants their daily limit set from their maintenance calories. */
  onSuggestLimit?: (calories: number) => void;
}

const num = (text: string) => (text.trim() === "" ? null : Number(text));
const fmt = (value: number | null, digits = 1) => (value === null ? "" : String(Number(value.toFixed(digits))));

/** Height, weight, birth date, sex and activity level: what the BMR estimate needs. */
export default function BodyStatsForm({ onSuggestLimit }: Props) {
  const [profile, setProfile] = useState<BodyProfile | null>(null);
  const [imperial, setImperialState] = useState(getImperial());
  const [weight, setWeight] = useState("");
  const [heightCm, setHeightCm] = useState("");
  const [feet, setFeet] = useState("");
  const [inches, setInches] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [sex, setSex] = useState<Sex>("");
  const [activity, setActivity] = useState<ActivityLevel>("sedentary");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const fill = (data: BodyProfile, useImperial: boolean) => {
    setProfile(data);
    setWeight(data.weight_kg === null ? "" : fmt(useImperial ? kgToLb(data.weight_kg) : data.weight_kg));
    setHeightCm(fmt(data.height_cm));
    if (data.height_cm !== null) {
      const parts = cmToFeetInches(data.height_cm);
      setFeet(String(parts.feet));
      setInches(String(parts.inches));
    } else {
      setFeet("");
      setInches("");
    }
    setBirthDate(data.birth_date ?? "");
    setSex(data.sex);
    setActivity(data.activity_level);
  };

  useEffect(() => {
    api
      .profile()
      .then((data) => fill(data, getImperial()))
      .catch((err: Error) => setError(err.message));
  }, []);

  const switchUnits = (next: boolean) => {
    setImperial(next);
    setImperialState(next);
    if (profile) fill({ ...profile, ...currentValues(imperial) }, next);
  };

  /** Form values converted to metric, as the API stores them. */
  function currentValues(useImperial: boolean) {
    const w = num(weight);
    const height = useImperial
      ? feet.trim() || inches.trim()
        ? feetInchesToCm(Number(feet || 0), Number(inches || 0))
        : null
      : num(heightCm);
    return {
      weight_kg: w === null ? null : useImperial ? lbToKg(w) : w,
      height_cm: height,
      birth_date: birthDate || null,
      sex,
      activity_level: activity,
    };
  }

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setMessage("");
    setError("");
    try {
      const values = currentValues(imperial);
      const data = await api.updateProfile({
        ...values,
        weight_kg: values.weight_kg === null ? null : Math.round(values.weight_kg * 10) / 10,
        height_cm: values.height_cm === null ? null : Math.round(values.height_cm * 10) / 10,
      });
      fill(data, imperial);
      setMessage("Saved.");
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <form className="card stack" onSubmit={save}>
      <div className="row-between">
        <h2 className="eyebrow">Body stats</h2>
        <div className="segmented" role="group" aria-label="Units">
          <button type="button" className={imperial ? "" : "active"} onClick={() => switchUnits(false)}>
            kg/cm
          </button>
          <button type="button" className={imperial ? "active" : ""} onClick={() => switchUnits(true)}>
            lb/ft
          </button>
        </div>
      </div>
      <p className="muted small">Used to estimate the calories you burn at rest (BMR) and your net calories each day.</p>

      <label>
        Weight ({imperial ? "lb" : "kg"})
        <input type="number" inputMode="decimal" min="0" step="0.1" value={weight} onChange={(e) => setWeight(e.target.value)} />
      </label>

      {imperial ? (
        <div className="grid4">
          <label>
            Height (ft)
            <input type="number" inputMode="numeric" min="0" max="8" step="1" value={feet} onChange={(e) => setFeet(e.target.value)} />
          </label>
          <label>
            (in)
            <input type="number" inputMode="numeric" min="0" max="11" step="1" value={inches} onChange={(e) => setInches(e.target.value)} />
          </label>
        </div>
      ) : (
        <label>
          Height (cm)
          <input type="number" inputMode="decimal" min="0" step="0.1" value={heightCm} onChange={(e) => setHeightCm(e.target.value)} />
        </label>
      )}

      <label>
        Birth date
        <input type="date" value={birthDate} onChange={(e) => setBirthDate(e.target.value)} />
      </label>

      <label>
        Sex (for the BMR formula)
        <select value={sex} onChange={(e) => setSex(e.target.value as Sex)}>
          <option value="">Prefer not to say (uses the average)</option>
          <option value="female">Female</option>
          <option value="male">Male</option>
        </select>
      </label>

      <label>
        Everyday activity
        <select value={activity} onChange={(e) => setActivity(e.target.value as ActivityLevel)}>
          {Object.entries(ACTIVITY_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <span className="muted small">If you log workouts and steps, choose Sedentary so they aren't counted twice.</span>
      </label>

      {profile?.bmr != null && (
        <div className="stats-row">
          <Stat label="BMR" value={`${profile.bmr.toLocaleString()} kcal`} />
          <Stat label="Maintenance" value={`${profile.maintenance_calories?.toLocaleString()} kcal`} />
          {profile.bmi != null && <Stat label="BMI" value={String(profile.bmi)} />}
        </div>
      )}
      {profile?.maintenance_calories != null && onSuggestLimit && (
        <p className="small">
          To lose about {imperial ? "1 lb" : "0.5 kg"} a week, eat around{" "}
          <button type="button" className="link" onClick={() => onSuggestLimit(Math.max(1200, profile.maintenance_calories! - 500))}>
            {Math.max(1200, profile.maintenance_calories - 500).toLocaleString()} kcal a day
          </button>{" "}
          (tap to use it as your daily limit, then save).
        </p>
      )}

      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}
      <button className="primary">Save body stats</button>
    </form>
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
