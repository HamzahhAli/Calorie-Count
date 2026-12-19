import { useId, useState } from "react";
import { goalProgress } from "../nutrition";

interface Props {
  label: string;
  value: number;
  goal: number;
  /** Fitness: passing the goal is good (stays green). Food: passing it is shown in red. */
  overIsGood?: boolean;
  /** Verb for the value in the tooltip, e.g. "eaten" or "burned". */
  verb?: string;
}

/** A thin progress line toward a calorie goal. Hover or focus shows percent and remaining. */
export default function GoalLine({ label, value, goal, overIsGood = false, verb = "so far" }: Props) {
  const [open, setOpen] = useState(false);
  const tipId = useId();
  const { percent, fill, remaining, over } = goalProgress(value, goal);
  const reached = goal > 0 && remaining === 0;
  const state = over > 0 && !overIsGood ? "over" : reached ? "reached" : "";
  const detail =
    over > 0
      ? `${over} kcal ${overIsGood ? "past goal" : "over goal"}`
      : reached
        ? "Goal reached"
        : `${remaining} kcal remaining`;

  return (
    <div
      className="goal-line"
      tabIndex={0}
      role="meter"
      aria-label={`${label} goal`}
      aria-valuemin={0}
      aria-valuemax={goal}
      aria-valuenow={Math.round(Math.min(value, goal))}
      aria-valuetext={`${percent}% of ${goal} kcal, ${detail}`}
      aria-describedby={tipId}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
      onClick={() => setOpen((o) => !o)}
    >
      <div className="goal-line-head small">
        <span>{label}</span>
        <span className="muted">
          {Math.round(value)} / {goal} kcal
        </span>
      </div>
      <div className="goal-track">
        <div className={`goal-fill ${state}`} style={{ width: `${fill}%` }} />
      </div>
      <div id={tipId} role="tooltip" className={open ? "goal-tip open" : "goal-tip"}>
        <strong>{percent}%</strong> of goal · {Math.round(value)} kcal {verb}
        <br />
        {detail}
      </div>
    </div>
  );
}
