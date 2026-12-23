import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { Account, Classroom } from "../types";
import { useApi } from "../useApi";

const grades = [
  { value: -1, label: "PP1" },
  { value: 0, label: "PP2" },
  ...Array.from({ length: 12 }, (_, i) => ({ value: i + 1, label: `Grade ${i + 1}` })),
];

export default function Classes() {
  const classes = useApi<Classroom[]>("/classes/");
  const users = useApi<Account[]>("/users/");
  const [editing, setEditing] = useState<Classroom | "new" | null>(null);
  const [error, setError] = useState("");

  const current = editing === "new" ? null : editing;
  const teachers = (users.data ?? []).filter((u) => u.role === "teacher" && u.is_active);

  async function save(values: Record<string, string>) {
    const body = { ...values, class_teacher: values.class_teacher || null };
    if (current) await api(`/classes/${current.id}/`, "PATCH", body);
    else await api("/classes/", "POST", body);
    await classes.reload();
  }

  async function remove(c: Classroom) {
    if (!window.confirm(`Delete ${c.name}?`)) return;
    setError("");
    try {
      await api(`/classes/${c.id}/`, "DELETE");
      await classes.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    }
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Classes</h2>
        <button className="primary" disabled={!users.data} onClick={() => setEditing("new")}>Add class</button>
      </div>
      {(error || classes.error) && <p className="error" role="alert">{error || classes.error}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Class</th><th>Class teacher</th><th>Learners</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {classes.data?.map((c) => (
              <tr key={c.id}>
                <td>{c.name}</td>
                <td>{c.class_teacher_name || <span className="muted">Not set</span>}</td>
                <td>{c.learner_count}</td>
                <td className="row-actions">
                  <button className="link" disabled={!users.data} onClick={() => setEditing(c)} aria-label={`Edit ${c.name}`}>Edit</button>
                  <button className="link danger" onClick={() => void remove(c)} aria-label={`Delete ${c.name}`}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {classes.data?.length === 0 && <p className="muted none">No classes yet. Add the first one.</p>}

      {editing && (
        <FormModal title={current ? "Edit class" : "Add class"} onClose={() => setEditing(null)} onSave={save}>
          <label>Grade
            <select name="grade" defaultValue={current?.grade ?? 1}>
              {grades.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}
            </select>
          </label>
          <label>Stream (optional)<input name="stream" defaultValue={current?.stream} maxLength={30} placeholder="East" /></label>
          <label>Class teacher
            <select name="class_teacher" defaultValue={current?.class_teacher ?? ""}>
              <option value="">Not set</option>
              {teachers.map((t) => <option key={t.id} value={t.id}>{t.first_name} {t.last_name}</option>)}
            </select>
          </label>
        </FormModal>
      )}
    </section>
  );
}
