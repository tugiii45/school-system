import { useState } from "react";
import { api } from "../api";
import { FormModal, Modal } from "../Modal";
import type { Exam, Term } from "../types";
import { useApi } from "../useApi";

type ClassProgress = { id: number; name: string; learners: number; subjects: { name: string; entered: number }[] };

// The administrator adds exams, checks that the marks are in, and publishes them.
export default function Exams() {
  const exams = useApi<Exam[]>("/results/exams/");
  const terms = useApi<Term[]>("/terms/");
  const [editing, setEditing] = useState<Exam | "new" | null>(null);
  const [checking, setChecking] = useState<Exam | null>(null);
  const [error, setError] = useState("");
  const current = editing === "new" ? null : editing;

  async function save(values: Record<string, string>) {
    if (current) await api(`/results/exams/${current.id}/`, "PATCH", values);
    else await api("/results/exams/", "POST", values);
    await exams.reload();
  }

  async function run(question: string, action: () => Promise<unknown>) {
    if (!window.confirm(question)) return;
    setError("");
    try {
      await action();
      await exams.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  const publish = (e: Exam, value: boolean) =>
    run(
      value
        ? `Publish ${e.name}? Parents will see the marks, and teachers can't change them.`
        : `Unpublish ${e.name}? Parents will stop seeing it, and teachers can change marks again.`,
      () => api(`/results/exams/${e.id}/`, "PATCH", { is_published: value }),
    );

  if (terms.data?.length === 0) {
    return <section className="card empty"><h2>Add a term first</h2><p className="muted">Every exam belongs to a term.</p><a href="#settings">Open School Settings</a></section>;
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Exams</h2>
        <button className="primary" disabled={!terms.data} onClick={() => setEditing("new")}>Add exam</button>
      </div>
      {(error || exams.error || terms.error) && <p className="error" role="alert">{error || exams.error || terms.error}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Exam</th><th>Term</th><th>Parents can see it</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {exams.data?.map((e) => (
              <tr key={e.id}>
                <td>{e.name}</td>
                <td>{e.term_name}</td>
                <td><span className={`badge ${e.is_published ? "green" : "amber"}`}>{e.is_published ? "Published" : "Not yet"}</span></td>
                <td className="row-actions">
                  <button className="link" onClick={() => setChecking(e)} aria-label={`Check marks of ${e.name}`}>Check marks</button>
                  <button className="link" onClick={() => void publish(e, !e.is_published)} aria-label={`${e.is_published ? "Unpublish" : "Publish"} ${e.name}`}>
                    {e.is_published ? "Unpublish" : "Publish"}
                  </button>
                  <button className="link" onClick={() => setEditing(e)} aria-label={`Edit ${e.name}`}>Edit</button>
                  <button className="link danger" onClick={() => void run(`Delete ${e.name}?`, () => api(`/results/exams/${e.id}/`, "DELETE"))} aria-label={`Delete ${e.name}`}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {exams.data?.length === 0 && <p className="muted none">No exams yet. Add the first one, such as Mid Term.</p>}

      {editing && (
        <FormModal title={current ? "Edit exam" : "Add exam"} onClose={() => setEditing(null)} onSave={save}>
          <label>Name<input name="name" defaultValue={current?.name} maxLength={60} placeholder="Mid Term" required /></label>
          <label>Term
            <select name="term" defaultValue={current?.term ?? terms.data?.find((t) => t.is_current)?.id}>
              {terms.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </label>
        </FormModal>
      )}
      {checking && <Progress exam={checking} onClose={() => setChecking(null)} />}
    </section>
  );
}

function Progress({ exam, onClose }: { exam: Exam; onClose: () => void }) {
  const progress = useApi<ClassProgress[]>(`/results/exams/${exam.id}/progress/`);
  return (
    <Modal title={`Marks for ${exam.name}`} onClose={onClose}>
      {progress.error && <p className="error" role="alert">{progress.error}</p>}
      <table>
        <thead><tr><th>Class</th><th>Marks entered</th></tr></thead>
        <tbody>
          {progress.data?.map((c) => (
            <tr key={c.id}>
              <td>{c.name}</td>
              <td className="wrap">
                {c.subjects.map((s) => (
                  <div key={s.name}>{s.name}: {s.entered} of {c.learners} {s.entered < c.learners && <span className="badge amber">Not finished</span>}</div>
                ))}
                {c.subjects.length === 0 && <span className="muted">None yet</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="actions"><button className="secondary" onClick={onClose}>Close</button></div>
    </Modal>
  );
}
