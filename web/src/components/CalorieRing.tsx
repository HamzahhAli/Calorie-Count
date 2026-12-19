interface Props {
  value: number;
  goal: number;
  /**
   * "limit": a ceiling you shouldn't pass (food). Turns red when over.
   * "target": something to reach (fitness). Shows done once reached.
   */
  mode?: "limit" | "target";
  title?: string;
}

export default function CalorieRing({ value, goal, mode = "limit", title }: Props) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const ratio = goal > 0 ? Math.min(value / goal, 1) : value > 0 ? 1 : 0;
  const passed = value > goal;
  const remaining = Math.round(goal - value);

  let fillClass = "ring-fill";
  let caption: string;
  if (mode === "limit") {
    if (passed) fillClass += " over";
    caption = passed ? "kcal over" : "kcal left";
  } else {
    fillClass += " fitness";
    caption = remaining <= 0 ? "goal hit!" : "kcal to go";
  }
  const verb = mode === "limit" ? "eaten" : "burned";

  return (
    <div className="ring-wrap">
      {title && <span className="ring-title small">{title}</span>}
      <div className="ring" role="img" aria-label={`${Math.round(value)} of ${goal} calories ${verb}`}>
        <svg viewBox="0 0 120 120" width="140" height="140">
          <circle cx="60" cy="60" r={radius} className="ring-track" />
          <circle
            cx="60"
            cy="60"
            r={radius}
            className={fillClass}
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - ratio)}
            transform="rotate(-90 60 60)"
          />
        </svg>
        <div className="ring-label">
          <strong>{mode === "target" && remaining <= 0 ? Math.round(value) : Math.abs(remaining)}</strong>
          <span className="small muted">{caption}</span>
          <span className="small muted">
            {Math.round(value)} / {goal}
          </span>
        </div>
      </div>
    </div>
  );
}
