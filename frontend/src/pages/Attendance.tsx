import { useState } from "react";
import type { Role } from "../api";
import { statuses } from "../statuses";
import type { ClassDay } from "../types";
import { formatDate, today, useApi } from "../useApi";
import Register from "./Register";

// Pick a day and a class. Teachers get only their own classes from Django.
export default function Attendance({ role }: { role: Role }) {
  const [date, setDate] = useState(today);
  const [chosen, setChosen] = useState<number | null>(null);
  const [unsaved, setUnsaved] = useState(false);
  const classes = useApi<ClassDay[]>(`/attendance/classes/?date=${date}`);

  // A teacher with one class goes straight to its register.
  const onlyOne = role === "teacher" && classes.data?.length === 1;
  const open = classes.data?.find((c) => c.id === chosen) ?? (onlyOne ? classes.data?.[0] : undefined);

  function leave(action: () => void) {
    if (unsaved && !window.confirm("You have marks that are not saved. Leave without saving?")) return;
    setUnsaved(false);
    action();
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>{open ? `${open.name} register` : "Class registers"}</h2>
        <label className="date-pick">
          Day
          <input
            type="date"
            value={date}
            max={today()}
            onChange={(e) => {
              const day = e.target.value;
              if (day && day <= today()) leave(() => setDate(day));
            }}
          />
        </label>
      </div>
      {classes.error && <p className="error" role="alert">{classes.error}</p>}

      {open && (
        <>
          {!onlyOne && <button className="link" onClick={() => leave(() => setChosen(null))}>← All classes</button>}
          {/* The key gives every class and day its own fresh register. */}
          <Register
            key={`${open.id} ${date}`}
            classId={open.id}
            date={date}
            onUnsaved={setUnsaved}
            onSaved={classes.reload}
          />
        </>
      )}

      {!open && classes.data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Class</th><th>Learners</th>
                {statuses.map((s) => <th key={s.id}>{s.label}</th>)}
                <th>Register</th><th><span className="hidden">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {classes.data.map((c) => {
                const marked = statuses.some((s) => c[s.id] > 0);
                return (
                  <tr key={c.id}>
                    <td>{c.name}</td>
                    <td>{c.learner_count}</td>
                    {statuses.map((s) => <td key={s.id}>{marked ? c[s.id] : "–"}</td>)}
                    <td><span className={`badge ${marked ? "green" : "amber"}`}>{marked ? "Marked" : "Not marked"}</span></td>
                    <td className="row-actions">
                      <button className="link" onClick={() => setChosen(c.id)} aria-label={`Open ${c.name}`}>Open</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {classes.data?.length === 0 && (
        <p className="muted none">
          {role === "teacher"
            ? "You have no class yet. Ask the administrator to make you a class teacher."
            : `No classes to show for ${formatDate(date)}. Add them on the Classes page.`}
        </p>
      )}
    </section>
  );
}
