import { useState } from "react";
import type { DashboardData, Slice } from "./sampleData";

const colors = ["var(--c-best)", "var(--c-good)", "var(--c-fair)", "var(--c-low)"];

export default function Donut({ chart }: { chart: DashboardData["chart"] & { slices: Slice[] } }) {
  const [active, setActive] = useState<number | null>(null);
  const { slices, goodSlices, caption } = chart;
  const sum = (count: number) => slices.slice(0, count).reduce((t, s) => t + s.percent, 0);
  const middle = active === null
    ? { value: sum(goodSlices), label: caption }
    : { value: slices[active].percent, label: slices[active].label };

  return (
    <div className="donut">
      <svg viewBox="0 0 120 120" role="img" aria-label={slices.map((s) => `${s.label} ${s.percent}%`).join(", ")}>
        {slices.map((s, i) => s.percent > 0 && (
          <circle
            key={s.label}
            cx="60" cy="60" r="48"
            fill="none"
            stroke={colors[i]}
            strokeWidth={active === i ? 18 : 15}
            pathLength="100"
            strokeDasharray={`${Math.max(s.percent - 0.8, 0.5)} 100`}
            strokeDashoffset={-sum(i)}
            transform="rotate(-90 60 60)"
            onMouseEnter={() => setActive(i)}
            onMouseLeave={() => setActive(null)}
          />
        ))}
        <text x="60" y="62" className="donut-value">{middle.value}%</text>
        <text x="60" y="75" className="donut-label">{middle.label}</text>
      </svg>
      <ul>
        {slices.map((s, i) => (
          <li key={s.label} onMouseEnter={() => setActive(i)} onMouseLeave={() => setActive(null)}>
            <i style={{ background: colors[i] }} /> {s.label} <b>{s.percent}%</b>
          </li>
        ))}
      </ul>
    </div>
  );
}
