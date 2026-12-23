import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { Assignment, ClassDay } from "../types";
import { formatDate, today, useApi } from "../useApi";
import Marking from "./Marking";

// The teacher's list of assignments.
export default function Assignments() {
  const assignments = useApi<Assignment[]>("/assignments/");
  const classes = useApi<ClassDay[]>("/attendance/classes/"); // the teacher's own classes
  const [editing, setEditing] = useState<Assignment | "new" | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [error, setError] = useState("");

  const current = editing === "new" ? null : editing;
  const open = assignments.data?.find((a) => a.id === openId);

  async function save(_: Record<string, string>, form: FormData) {
    const file = form.get("pdf");
    if (file instanceof File) {
      if (file.size === 0) form.delete("pdf"); // no file was chosen
      if (file.size > 10 * 1024 * 1024) throw new Error("The PDF is bigger than 10 MB.");
    }
    if (current) await api(`/assignments/${current.id}/`, "PATCH", form);
    else await api("/assignments/", "POST", form);
    await assignments.reload();
  }

  async function remove(a: Assignment) {
    if (!window.confirm(`Delete "${a.title}"?`)) return;
    setError("");
    try {
      await api(`/assignments/${a.id}/`, "DELETE");
      await assignments.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    }
  }

  if (open) {
    return <Marking assignment={open} onBack={() => setOpenId(null)} onMarked={assignments.reload} />;
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Assignments</h2>
        <button className="primary" disabled={!classes.data?.length} onClick={() => setEditing("new")}>Set assignment</button>
      </div>
      {(error || assignments.error || classes.error) && (
        <p className="error" role="alert">{error || assignments.error || classes.error}</p>
      )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Assignment</th><th>Subject</th><th>Class</th><th>Due</th><th>Handed in</th><th>To mark</th><th><span className="hidden">Actions</span></th></tr>
          </thead>
          <tbody>
            {assignments.data?.map((a) => (
              <tr key={a.id}>
                <td>{a.title} {a.has_pdf && <span className="badge blue">PDF</span>}</td>
                <td>{a.subject}</td>
                <td>{a.classroom_name}</td>
                <td>{formatDate(a.due_date)}</td>
                <td>{a.submitted_count} of {a.learner_count}</td>
                <td>{a.to_mark_count > 0 ? <span className="badge amber">{a.to_mark_count}</span> : "0"}</td>
                <td className="row-actions">
                  <button className="link" onClick={() => setOpenId(a.id)} aria-label={`Open ${a.title}`}>Open</button>
                  <button className="link" onClick={() => setEditing(a)} aria-label={`Edit ${a.title}`}>Edit</button>
                  {a.submitted_count === 0 && (
                    <button className="link danger" onClick={() => void remove(a)} aria-label={`Delete ${a.title}`}>Delete</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {classes.data?.length === 0 ? (
        <p className="muted none">You have no class yet. Ask the administrator to make you a class teacher.</p>
      ) : (
        assignments.data?.length === 0 && <p className="muted none">No assignments yet. Set the first one.</p>
      )}

      {editing && (
        <FormModal title={current ? "Edit assignment" : "Set assignment"} onClose={() => setEditing(null)} onSave={save}>
          {current ? (
            <input type="hidden" name="classroom" value={current.classroom} />
          ) : (
            <label>Class
              <select name="classroom">
                {classes.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </label>
          )}
          <label>Subject<input name="subject" defaultValue={current?.subject} maxLength={60} required /></label>
          <label className="wide">Title<input name="title" defaultValue={current?.title} maxLength={120} required /></label>
          <label className="wide">Instructions (empty if they are all in the PDF)
            <textarea name="instructions" rows={5} maxLength={10000} defaultValue={current?.instructions} />
          </label>
          <label className="wide">{current?.has_pdf ? "Replace the attached PDF" : "Attach a PDF (optional, up to 10 MB)"}
            <input name="pdf" type="file" accept="application/pdf" />
          </label>
          {current?.has_pdf && (
            <label className="wide tick"><input name="remove_pdf" type="checkbox" value="true" /> Remove the attached PDF</label>
          )}
          <label>Due date<input name="due_date" type="date" min={current ? undefined : today()} defaultValue={current?.due_date} required /></label>
          <label>Marks out of (empty for comments only)
            <input name="max_marks" type="number" min={1} max={1000} defaultValue={current?.max_marks ?? ""} />
          </label>
        </FormModal>
      )}
    </section>
  );
}
