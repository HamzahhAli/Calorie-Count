import { useEffect, useState } from "react";
import { api } from "../api";
import { describeBalance, formatWeightChange, getImperial } from "../body";
import { todayISO } from "../nutrition";
import type { EnergyHistory } from "../types";

/** Average net calories over a range and the weight change it points to. */
export default function NetBalanceSummary({ days }: { days: number }) {
  const [data, setData] = useState<EnergyHistory | null>(null);

  useEffect(() => {
    api
      .energyHistory(days, todayISO())
      .then(setData)
      .catch(() => setData(null));
  }, [days]);

  if (!data || !data.profile_complete || data.logged_days === 0) return null;

  return (
    <section className="card stack energy">
      <div className="row-between">
        <h2>Net balance</h2>
        <span className={`badge ${data.balance ?? "maintenance"}`}>
          {describeBalance(data.average_net_calories, data.balance)} / day
        </span>
      </div>
      <p className="muted small">
        Over {data.logged_days} logged day{data.logged_days === 1 ? "" : "s"}: {Math.round(data.total_net_calories ?? 0).toLocaleString()} kcal
        net, about {formatWeightChange(data.estimated_weight_change_kg ?? 0, getImperial())} (7,700 kcal ≈ 1 kg of body fat).
      </p>
    </section>
  );
}
