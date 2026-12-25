import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { LessonTime } from "../types";
import { plural, useApi } from "../useApi";

// When the lessons and breaks are. The same for every class, from Monday to Friday.
export default function LessonTimes() {
  const times = useApi<LessonTime[]>("/timetable/periods/");
  const [editing, setEditing] = useState<LessonTime | "new" | null>(null);
  const [error, setError] = useState("");
  const current = editing === "new" ? null : editing;
  const last = times.data?.at(-1);

  async function run(work: () => Promise<unknown>) {
    setError("");
    try {
      await work();
      await times.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "That did not work.");
    }
  }

  function remove(t: LessonTime) {
    const warning = t.lesson_count ? ` ${plural(t.lesson_count, "lesson")} at this time will be removed from the timetables too.` : "";
    if (window.confirm(`Delete ${t.name}?${warning}`)) void run(() => api(`/timetable/periods/${t.id}/`, "DELETE"));
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Lesson times</h2>
        <button className="primary" onClick={() => setEditing("new")}>Add a time</button>
      </div>
      <p className="muted">These are the same for every class, from Monday to Friday. If a class goes home early, leave its last lessons empty.</p>
      {(error || times.error) && <p className="error" role="alert">{error || times.error}</p>}
      {times.data?.length === 0 && (
        <div className="empty">
          <h2>No times yet</h2>
          <p className="muted">Start with a usual day of 8 lessons, from 08:00 to 15:20. Then change it to fit your school.</p>
          <button className="primary" onClick={() => void run(() => api("/timetable/periods/example/", "POST"))}>Use a usual day</button>
        </div>
      )}
      {times.data !== null && times.data.length > 0 && (
        <div className="table-wrap report-comment">
          <table>
            <thead><tr><th>Name</th><th>From</th><th>To</th><th>Type</th><th><span className="hidden">Actions</span></th></tr></thead>
            <tbody>
              {times.data.map((t) => (
                <tr key={t.id}>
                  <td>{t.name}</td><td>{t.start.slice(0, 5)}</td><td>{t.end.slice(0, 5)}</td>
                  <td><span className={`badge ${t.is_break ? "amber" : "blue"}`}>{t.is_break ? "Break" : "Lesson"}</span></td>
                  <td className="row-actions">
                    <button className="link" onClick={() => setEditing(t)} aria-label={`Edit ${t.name}`}>Edit</button>
                    <button className="link danger" onClick={() => remove(t)} aria-label={`Delete ${t.name}`}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && (
        <FormModal
          title={current ? `Edit ${current.name}` : "Add a time"}
          onClose={() => setEditing(null)}
          onSave={async (v) => {
            const body = { ...v, is_break: v.is_break === "yes" };
            await api(`/timetable/periods/${current ? `${current.id}/` : ""}`, current ? "PATCH" : "POST", body);
            await times.reload();
          }}
        >
          <label>Name<input name="name" maxLength={30} placeholder="Lesson 1" defaultValue={current?.name} required /></label>
          <label>Type
            <select name="is_break" defaultValue={current?.is_break ? "yes" : "no"}>
              <option value="no">Lesson</option>
              <option value="yes">Break</option>
            </select>
          </label>
          <label>From<input name="start" type="time" defaultValue={(current?.start ?? last?.end ?? "08:00").slice(0, 5)} required /></label>
          <label>To<input name="end" type="time" defaultValue={current?.end.slice(0, 5)} required /></label>
        </FormModal>
      )}
    </section>
  );
}
