import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { Subject } from "../types";
import { useApi } from "../useApi";

// The school's list of subjects, shown on the School Settings page.
export default function Subjects() {
  const subjects = useApi<Subject[]>("/subjects/");
  const [editing, setEditing] = useState<Subject | "new" | null>(null);
  const [error, setError] = useState("");
  const current = editing === "new" ? null : editing;

  async function save(values: Record<string, string>) {
    if (current) await api(`/subjects/${current.id}/`, "PATCH", values);
    else await api("/subjects/", "POST", values);
    await subjects.reload();
  }

  async function remove(s: Subject) {
    if (!window.confirm(`Delete ${s.name}?`)) return;
    setError("");
    try {
      await api(`/subjects/${s.id}/`, "DELETE");
      await subjects.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    }
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Subjects</h2>
        <button className="primary" onClick={() => setEditing("new")}>Add subject</button>
      </div>
      {(error || subjects.error) && <p className="error" role="alert">{error || subjects.error}</p>}
      <table>
        <thead><tr><th>Subject</th><th><span className="hidden">Actions</span></th></tr></thead>
        <tbody>
          {subjects.data?.map((s) => (
            <tr key={s.id}>
              <td className="wrap">{s.name}</td>
              <td className="row-actions">
                <button className="link" onClick={() => setEditing(s)} aria-label={`Rename ${s.name}`}>Rename</button>
                <button className="link danger" onClick={() => void remove(s)} aria-label={`Delete ${s.name}`}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {subjects.data?.length === 0 && <p className="muted none">No subjects yet.</p>}
      {editing && (
        <FormModal title={current ? "Rename subject" : "Add subject"} onClose={() => setEditing(null)} onSave={save}>
          <label className="wide">Name<input name="name" defaultValue={current?.name} maxLength={60} required /></label>
        </FormModal>
      )}
    </section>
  );
}
