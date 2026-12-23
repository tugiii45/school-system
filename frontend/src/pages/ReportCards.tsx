import { useState } from "react";
import { api } from "../api";
import { PdfButton } from "../homework";
import { FormModal } from "../Modal";
import { LevelBadge, ResultTable } from "../ResultTable";
import type { ClassResults, Term } from "../types";
import { useApi } from "../useApi";

type ClassChoice = { id: number; name: string; is_mine: boolean };

// For the administrator, any class. For a teacher, the class they are class teacher of.
export default function ReportCards({ isAdmin }: { isAdmin: boolean }) {
  const choices = useApi<ClassChoice[]>("/results/choices/");
  const terms = useApi<Term[]>("/terms/");
  const [classId, setClassId] = useState("");
  const [termId, setTermId] = useState("");

  const classes = choices.data?.filter((c) => isAdmin || c.is_mine) ?? [];
  // Start on the only class, and on this term or the newest one.
  const room = classId || (classes.length === 1 ? String(classes[0].id) : "");
  const term = termId || String((terms.data?.find((t) => t.is_current) ?? terms.data?.[0])?.id ?? "");

  return (
    <section className="card">
      {(choices.error || terms.error) && <p className="error" role="alert">{choices.error || terms.error}</p>}
      <div className="pickers">
        <label>Class
          <select value={room} onChange={(e) => setClassId(e.target.value)}>
            <option value="" disabled>Choose</option>
            {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
        <label>Term
          <select value={term} onChange={(e) => setTermId(e.target.value)}>
            {terms.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </label>
      </div>
      {room && term
        ? <ClassReports key={`${room} ${term}`} room={room} term={term} isAdmin={isAdmin} />
        : <p className="muted none">Choose a class.</p>}
    </section>
  );
}

function ClassReports({ room, term, isAdmin }: { room: string; term: string; isAdmin: boolean }) {
  const results = useApi<ClassResults>(`/results/class/?classroom=${room}&term=${term}`);
  const [openId, setOpenId] = useState<number | null>(null);
  const open = results.data?.learners.find((l) => l.id === openId);
  const field = isAdmin ? "head_comment" : "teacher_comment";

  if (results.error) return <p className="error" role="alert">{results.error}</p>;
  if (!results.data) return <p className="muted none">Loading...</p>;
  const { exams, learners } = results.data;
  if (exams.length === 0) return <p className="muted none">No marks for this class in this term yet.</p>;

  async function saveComment(values: Record<string, string>) {
    await api("/results/comment/", "POST", { learner: openId, term, comment: values.comment });
    await results.reload();
  }

  return (
    <>
      <div className="card-head report-comment">
        <span className="muted">
          {exams.map((e) => `${e.name}${e.is_published ? "" : " (not published)"}`).join(", ")}
        </span>
        <PdfButton path={`/results/class/pdf/?classroom=${room}&term=${term}`} label="All report cards (PDF)" />
      </div>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Learner</th><th>Subjects</th><th>Average</th><th>Level</th><th>Your comment</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {learners.map((l) => (
              <tr key={l.id}>
                <td>{l.name}</td>
                <td>{l.rows.length}</td>
                <td>{l.average === null ? "–" : `${l.average}%`}</td>
                <td><LevelBadge level={l.level} /></td>
                <td className="wrap">{l[field] || <span className="muted">None</span>}</td>
                <td className="row-actions">
                  <button className="link" disabled={l.rows.length === 0} onClick={() => setOpenId(l.id)} aria-label={`Open ${l.name}`}>Open</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {open && (
        <FormModal title={open.name} onClose={() => setOpenId(null)} onSave={saveComment}>
          <div className="wide"><ResultTable exams={exams} result={open} /></div>
          {isAdmin && open.teacher_comment && <p className="wide"><strong>Class teacher:</strong> {open.teacher_comment}</p>}
          <label className="wide">{isAdmin ? "Head teacher's comment" : "Class teacher's comment"}
            <textarea name="comment" rows={3} maxLength={300} defaultValue={open[field]} />
          </label>
          <div className="wide"><PdfButton path={`/results/report/${open.id}/${term}/`} label="Open report card (PDF)" /></div>
        </FormModal>
      )}
    </>
  );
}
