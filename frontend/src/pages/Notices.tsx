import { useState } from "react";
import { api } from "../api";
import Icon from "../Icon";
import { FormModal } from "../Modal";
import type { Notice } from "../types";
import { formatDate, useApi } from "../useApi";

const audiences = { everyone: "Everyone", staff: "Staff only", parents: "Parents only" };

export default function Notices({ canWrite }: { canWrite: boolean }) {
  const notices = useApi<Notice[]>("/notices/");
  const [editing, setEditing] = useState<Notice | "new" | null>(null);
  const [error, setError] = useState("");
  const current = editing === "new" ? null : editing;

  async function save(values: Record<string, string>) {
    if (current) await api(`/notices/${current.id}/`, "PATCH", values);
    else await api("/notices/", "POST", values);
    await notices.reload();
  }

  async function remove(n: Notice) {
    if (!window.confirm(`Delete "${n.title}"?`)) return;
    setError("");
    try {
      await api(`/notices/${n.id}/`, "DELETE");
      await notices.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    }
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Notices</h2>
        {canWrite && <button className="primary" onClick={() => setEditing("new")}>Add notice</button>}
      </div>
      {(error || notices.error) && <p className="error" role="alert">{error || notices.error}</p>}
      <ul className="notices">
        {notices.data?.map((n) => (
          <li key={n.id}>
            <span className="tile blue"><Icon name="megaphone" /></span>
            <div>
              <strong>{n.title}</strong>
              <p className="notice-body">{n.body}</p>
              <small className="text-blue">{formatDate(n.created_at)}{canWrite && ` · ${audiences[n.audience]}`}</small>
              {canWrite && (
                <div className="row-actions">
                  <button className="link" onClick={() => setEditing(n)} aria-label={`Edit ${n.title}`}>Edit</button>
                  <button className="link danger" onClick={() => void remove(n)} aria-label={`Delete ${n.title}`}>Delete</button>
                </div>
              )}
            </div>
          </li>
        ))}
        {notices.data?.length === 0 && <li className="muted">No notices yet.</li>}
      </ul>

      {editing && (
        <FormModal title={current ? "Edit notice" : "Add notice"} onClose={() => setEditing(null)} onSave={save}>
          <label className="wide">Title<input name="title" defaultValue={current?.title} maxLength={120} required /></label>
          <label className="wide">Message<textarea name="body" rows={5} defaultValue={current?.body} required /></label>
          <label className="wide">Who can see it
            <select name="audience" defaultValue={current?.audience ?? "everyone"}>
              {Object.entries(audiences).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </label>
        </FormModal>
      )}
    </section>
  );
}
