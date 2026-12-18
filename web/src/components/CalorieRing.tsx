interface Props {
  eaten: number;
  limit: number;
}

export default function CalorieRing({ eaten, limit }: Props) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const ratio = limit > 0 ? Math.min(eaten / limit, 1) : 0;
  const over = eaten > limit;
  const remaining = Math.round(limit - eaten);

  return (
    <div className="ring" role="img" aria-label={`${Math.round(eaten)} of ${limit} calories eaten`}>
      <svg viewBox="0 0 120 120" width="140" height="140">
        <circle cx="60" cy="60" r={radius} className="ring-track" />
        <circle
          cx="60"
          cy="60"
          r={radius}
          className={over ? "ring-fill over" : "ring-fill"}
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - ratio)}
          transform="rotate(-90 60 60)"
        />
      </svg>
      <div className="ring-label">
        <strong>{Math.abs(remaining)}</strong>
        <span className="small muted">{over ? "kcal over" : "kcal left"}</span>
        <span className="small muted">
          {Math.round(eaten)} / {limit}
        </span>
      </div>
    </div>
  );
}
