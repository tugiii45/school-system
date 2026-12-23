import { useState } from "react";
import { api } from "../api";
import { PdfButton } from "../homework";
import { FormModal } from "../Modal";
import type { Assignment, ClassWork } from "../types";
import { formatDate, today, useApi } from "../useApi";

type Props = { assignment: Assignment; onBack: () => void; onMarked: () => Promise<void> };

// Everyone in the class for one assignment. Open a learner to read and mark.
export default function Marking({ assignment: a, onBack, onMarked }: Props) {
  const work = useApi<ClassWork[]>(`/assignments/${a.id}/submissions/`);
  const [openId, setOpenId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const open = work.data?.find((w) => w.learner === openId);
  const late = today() > a.due_date;

  async function save(values: Record<string, string>) {
    await api(`/assignments/submissions/${open?.submission?.id}/mark/`, "POST", {
      score: values.score ? Number(values.score) : null,
      feedback: values.feedback,
    });
    await Promise.all([work.reload(), onMarked()]);
  }

  async function excuse(learner: number, excused: boolean) {
    setError("");
    try {
      await api(`/assignments/${a.id}/excuse/`, "POST", { learner, excused });
      await work.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  return (
    <section className="card">
      <button className="link back" onClick={onBack}>← All assignments</button>
      <div className="card-head">
        <h2>{a.title}</h2>
        <span className="muted">{a.classroom_name} · {a.subject_name} · Due {formatDate(a.due_date)}</span>
      </div>
      {a.instructions && <p className="notice-body instructions">{a.instructions}</p>}
      {a.has_pdf && (
        <div className="question-pdf"><PdfButton path={`/assignments/${a.id}/pdf/`} label="Open the questions (PDF)" /></div>
      )}
      {(error || work.error) && <p className="error" role="alert">{error || work.error}</p>}
      <p className="muted excuse-tip">Excuse a learner who was sick or had a good reason, so it doesn't break their homework streak.</p>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Learner</th><th>Work</th><th>Handed in</th><th>Marks</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {work.data?.map(({ learner, name, submission: s, is_excused, excused_by_teacher }) => (
              <tr key={learner}>
                <td>{name}</td>
                <td>
                  {is_excused && <span className="badge blue">Excused</span>}{" "}
                  {!s && !is_excused && <span className={`badge ${late ? "red" : "purple"}`}>{late ? "Missing" : "Not yet"}</span>}
                  {s && <span className={`badge ${s.is_late ? "amber" : "green"}`}>{s.is_late ? "Late" : "On time"}</span>}
                </td>
                <td>{s ? formatDate(s.submitted_at) : "–"}</td>
                <td>{s?.marked_at ? (s.score !== null ? `${s.score} / ${a.max_marks}` : "Commented") : "–"}</td>
                <td className="row-actions">
                  {(!s || s.is_late) && !is_excused && (
                    <button className="link" onClick={() => void excuse(learner, true)} aria-label={`Excuse ${name}`}>Excuse</button>
                  )}
                  {excused_by_teacher && (
                    <button className="link" onClick={() => void excuse(learner, false)} aria-label={`Undo excuse for ${name}`}>Undo excuse</button>
                  )}
                  {s && (
                    <button className="link" onClick={() => setOpenId(learner)} aria-label={`${s.marked_at ? "Review" : "Mark"} ${name}`}>
                      {s.marked_at ? "Review" : "Mark"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {work.data?.length === 0 && <p className="muted none">This class has no learners yet.</p>}

      {open?.submission && (
        <FormModal title={open.name} onClose={() => setOpenId(null)} onSave={save}>
          <div className="wide work-shown">
            {open.submission.text && <p className="notice-body answer">{open.submission.text}</p>}
            {open.submission.has_pdf && <PdfButton path={`/assignments/submissions/${open.submission.id}/pdf/`} />}
          </div>
          {a.max_marks !== null && (
            <label>Marks out of {a.max_marks}
              <input name="score" type="number" min={0} max={a.max_marks} defaultValue={open.submission.score ?? ""} required />
            </label>
          )}
          <label className="wide">Comment for the learner
            <textarea name="feedback" rows={4} maxLength={5000} defaultValue={open.submission.feedback} required={a.max_marks === null} />
          </label>
        </FormModal>
      )}
    </section>
  );
}
