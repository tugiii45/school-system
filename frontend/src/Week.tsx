import { useState } from "react";
import type { Period, Week as WeekData } from "./types";

export const days = [
  { id: 1, name: "Monday" }, { id: 2, name: "Tuesday" }, { id: 3, name: "Wednesday" },
  { id: 4, name: "Thursday" }, { id: 5, name: "Friday" },
];

// 1 is Monday. On a weekend there is no school day to point at.
const schoolDay = () => {
  const day = new Date().getDay();
  return day >= 1 && day <= 5 ? day : 0;
};

export const Times = ({ period }: { period: Period }) => <small>{period.start} – {period.end}</small>;

// A timetable to read. A computer shows the whole week, and a phone shows one day at a time.
export default function Week({ week, empty }: { week: WeekData; empty: string }) {
  const [today] = useState(schoolDay);
  const [day, setDay] = useState(today || 1);

  if (week.lessons.length === 0) return <p className="muted none">{empty}</p>;
  const at = (d: number, p: Period) => week.lessons.filter((l) => l.day === d && l.period === p.id);
  const cell = (d: number, p: Period) => at(d, p).map((l, i) => (
    <div key={i}><strong>{l.name}</strong>{l.note && <small>{l.note}</small>}</div>
  ));

  return (
    <>
      <div className="table-wrap week-table">
        <table className="week">
          <thead>
            <tr><th>Time</th>{days.map((d) => <th key={d.id} className={d.id === today ? "today" : ""}>{d.name}{d.id === today && <span className="hidden"> (today)</span>}</th>)}</tr>
          </thead>
          <tbody>
            {week.periods.map((p) => (
              <tr key={p.id} className={p.is_break ? "rest" : ""}>
                <th scope="row">{p.name}<Times period={p} /></th>
                {p.is_break ? <td colSpan={5} /> : days.map((d) => <td key={d.id} className={d.id === today ? "today" : ""}>{cell(d.id, p)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="week-day">
        <div className="day-picker" role="group" aria-label="Day">
          {days.map((d) => (
            <button key={d.id} type="button" aria-pressed={d.id === day} aria-label={d.name} onClick={() => setDay(d.id)}>
              {d.name.slice(0, 3)}{d.id === today && <i aria-hidden="true" />}
            </button>
          ))}
        </div>
        <ul>
          {week.periods.map((p) => (
            <li key={p.id} className={p.is_break ? "rest" : ""}>
              <Times period={p} />
              <div>{p.is_break ? p.name : at(day, p).length ? cell(day, p) : <span className="muted">Free</span>}</div>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
