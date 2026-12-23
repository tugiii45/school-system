import { useEffect, useState } from "react";
import type { User } from "../api";
import { useOffline } from "../offline";
import { statuses } from "../statuses";
import type { ClassDay } from "../types";
import { formatDate, today, useApi } from "../useApi";
import Register from "./Register";

// Pick a day and a class. Teachers get only their own classes from Django, or from the
// copy on their device when there is no internet.
export default function Attendance({ user }: { user: User }) {
  const isTeacher = user.role === "teacher";
  const [date, setDate] = useState(today);
  const [chosen, setChosen] = useState<number | null>(null);
  const [unsaved, setUnsaved] = useState(false);
  const online = useApi<ClassDay[]>(`/attendance/classes/?date=${date}`);
  const device = useOffline(user.id);
  const { reload } = online;

  const offline = isTeacher && online.offline;
  const classes: (Partial<ClassDay> & { id: number; name: string })[] | null = offline ? device.classes : online.data;
  const problems = device.waiting.filter((w) => w.problem);

  // When a waiting register is sent, show the new totals.
  const waitingCount = device.waiting.length;
  useEffect(() => {
    void reload();
  }, [waitingCount, reload]);

  // A teacher with one class goes straight to its register.
  const onlyOne = isTeacher && classes?.length === 1;
  const open = classes?.find((c) => c.id === chosen) ?? (onlyOne ? classes?.[0] : undefined);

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
      {online.error && !offline && <p className="error" role="alert">{online.error}</p>}
      {problems.map((w) => (w.classroom !== open?.id || w.date !== date) && (
        <p className="warning" key={`${w.classroom} ${w.date}`}>
          {w.className}, {formatDate(w.date)}: this register is not sent.{" "}
          <button className="link" onClick={() => leave(() => { setDate(w.date); setChosen(w.classroom); })}>Look at it</button>
        </p>
      ))}

      {open && (
        <>
          {!onlyOne && <button className="link" onClick={() => leave(() => setChosen(null))}>← All classes</button>}
          {/* The key gives every class and day its own fresh register. */}
          <Register
            key={`${open.id} ${date}`}
            user={user}
            classId={open.id}
            className={open.name}
            date={date}
            onUnsaved={setUnsaved}
            onSaved={reload}
          />
        </>
      )}

      {!open && classes && classes.length > 0 && (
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
              {classes.map((c) => {
                const marked = statuses.some((s) => (c[s.id] ?? 0) > 0);
                const waits = device.waiting.some((w) => w.classroom === c.id && w.date === date);
                return (
                  <tr key={c.id}>
                    <td>{c.name}</td>
                    <td>{c.learner_count ?? device.classes.find((d) => d.id === c.id)?.learners.length}</td>
                    {statuses.map((s) => <td key={s.id}>{marked ? c[s.id] : "–"}</td>)}
                    <td>
                      <span className={`badge ${waits ? "amber" : marked ? "green" : offline ? "blue" : "amber"}`}>
                        {waits ? "Waiting to send" : marked ? "Marked" : offline ? "Not known offline" : "Not marked"}
                      </span>
                    </td>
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
      {classes?.length === 0 && (
        <p className="muted none">
          {offline
            ? "Your class list is not on this device yet. Open the app once with internet, then it works offline."
            : isTeacher
              ? "You have no class yet. Ask the administrator to make you a class teacher."
              : `No classes to show for ${formatDate(date)}. Add them on the Classes page.`}
        </p>
      )}
    </section>
  );
}
