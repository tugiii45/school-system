import { useState } from "react";
import Icon from "./Icon";

const dayNames = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function Calendar() {
  const today = new Date();
  const [month, setMonth] = useState(new Date(today.getFullYear(), today.getMonth(), 1));

  // Start from the Monday on or before the 1st, and show whole weeks.
  const offset = (month.getDay() + 6) % 7;
  const daysInMonth = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const cells = Math.ceil((offset + daysInMonth) / 7) * 7;
  const days = Array.from(
    { length: cells },
    (_, i) => new Date(month.getFullYear(), month.getMonth(), i - offset + 1),
  );

  const move = (by: number) => setMonth(new Date(month.getFullYear(), month.getMonth() + by, 1));

  return (
    <section className="card">
      <div className="card-head">
        <h2>Calendar</h2>
        <div className="month">
          <button className="icon-button" aria-label="Previous month" onClick={() => move(-1)}><Icon name="left" size={16} /></button>
          <span aria-live="polite">{month.toLocaleDateString("en-GB", { month: "long", year: "numeric" })}</span>
          <button className="icon-button" aria-label="Next month" onClick={() => move(1)}><Icon name="right" size={16} /></button>
        </div>
      </div>
      <div className="calendar">
        {dayNames.map((d) => <span key={d} className="day-name">{d}</span>)}
        {days.map((d) => {
          const isToday = d.toDateString() === today.toDateString();
          const classes = [
            d.getMonth() !== month.getMonth() && "other",
            d.getDay() === 0 && "sunday",
            isToday && "today",
          ].filter(Boolean).join(" ");
          return (
            <span key={d.toISOString()} className={classes} aria-current={isToday ? "date" : undefined}>
              {d.getDate()}
            </span>
          );
        })}
      </div>
    </section>
  );
}
