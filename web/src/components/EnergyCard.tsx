import { useEffect, useState } from "react";
import { api } from "../api";
import { describeBalance } from "../body";
import type { DayEnergy } from "../types";

interface Props {
  date: string;
  /** Changes whenever the day's food log changes, so the card reloads. */
  refreshKey: number;
  onEditProfile?: () => void;
}

const kcal = (value: number | null) => (value === null ? "–" : Math.abs(Math.round(value)).toLocaleString());
const signed = (value: number | null) => (value === null ? "–" : `${value > 0 ? "+" : value < 0 ? "−" : ""}${kcal(value)}`);

/** Food in vs. calories burned (BMR, everyday activity, workouts, steps) for one day. */
export default function EnergyCard({ date, refreshKey, onEditProfile }: Props) {
  const [energy, setEnergy] = useState<DayEnergy | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .energy(date)
      .then((data) => {
        setEnergy(data);
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  }, [date, refreshKey]);

  if (error) return <p className="error">{error}</p>;
  if (!energy) return null;

  if (!energy.profile_complete) {
    return (
      <section className="card stack energy">
        <h2 className="eyebrow">Net calories</h2>
        <p className="muted">
          Add your height, weight and birth date to see how many calories you burn just by existing (your BMR), and whether
          you're in a deficit or a surplus.
        </p>
        {onEditProfile && (
          <button className="primary" onClick={onEditProfile}>
            Add body stats
          </button>
        )}
      </section>
    );
  }

  const balance = energy.balance ?? "maintenance";
  const everyday = (energy.baseline_burn ?? 0) - (energy.bmr ?? 0);

  return (
    <section className="card stack energy">
      <div className="row-between">
        <h2 className="eyebrow">Net calories</h2>
        <span className={`badge ${balance}`}>{describeBalance(energy.net_calories, energy.balance)}</span>
      </div>
      <dl className="energy-rows">
        <Row label="Food eaten" value={`+${kcal(energy.food_calories)}`} />
        <Row label="Resting burn (BMR)" value={`−${kcal(energy.bmr)}`} hint="Calories your body uses at rest" />
        <Row label="Everyday activity" value={`−${kcal(everyday)}`} hint={`Activity level × ${energy.activity_factor}`} />
        {energy.workout_calories > 0 && <Row label="Workouts" value={`−${kcal(energy.workout_calories)}`} />}
        {energy.steps > 0 && (
          <Row label="Steps" value={`−${kcal(energy.step_calories)}`} hint={`${energy.steps.toLocaleString()} steps`} />
        )}
        <Row label="Total burned" value={`−${kcal(energy.total_burn)}`} strong />
        <Row label="Net" value={signed(energy.net_calories)} strong />
      </dl>
      <p className="muted small">
        Burn is an estimate for the whole day (Mifflin-St Jeor BMR). Pick "Sedentary" in Settings if you log workouts and
        steps, so they aren't counted twice.
      </p>
    </section>
  );
}

function Row({ label, value, hint, strong }: { label: string; value: string; hint?: string; strong?: boolean }) {
  return (
    <div className={strong ? "energy-row strong" : "energy-row"}>
      <dt>
        {label}
        {hint && <span className="muted small"> · {hint}</span>}
      </dt>
      <dd>{value}</dd>
    </div>
  );
}
