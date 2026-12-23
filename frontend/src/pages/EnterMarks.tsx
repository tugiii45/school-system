import { useState } from "react";
import type { Exam, TeachingChoice } from "../types";
import { useApi } from "../useApi";
import MarkSheet from "./MarkSheet";

type Props = { mayLeave: () => boolean; onUnsaved: (unsaved: boolean) => void };

// Choose the exam, class and subject. Teachers are offered only what they teach.
export default function EnterMarks({ mayLeave, onUnsaved }: Props) {
  const exams = useApi<Exam[]>("/results/exams/");
  const classes = useApi<TeachingChoice[]>("/results/choices/");
  const [exam, setExam] = useState("");
  const [classId, setClassId] = useState("");
  const [subject, setSubject] = useState("");

  const chosen = classes.data?.find((c) => String(c.id) === classId);
  const problem = exams.error || classes.error;

  function change(action: () => void) {
    if (mayLeave()) action();
  }

  if (problem) return <p className="error" role="alert">{problem}</p>;
  if (exams.data?.length === 0) {
    return <section className="card empty"><h2>No exams yet</h2><p className="muted">The administrator adds exams first, such as Mid Term.</p></section>;
  }
  if (classes.data?.length === 0) {
    return <section className="card empty"><h2>No classes yet</h2><p className="muted">Ask the administrator to add you to a class or subject.</p></section>;
  }

  return (
    <section className="card">
      <div className="pickers">
        <label>Exam
          <select value={exam} onChange={(e) => change(() => setExam(e.target.value))}>
            <option value="" disabled>Choose</option>
            {exams.data?.map((e) => <option key={e.id} value={e.id}>{e.name}, {e.term_name}</option>)}
          </select>
        </label>
        <label>Class
          <select value={classId} onChange={(e) => change(() => { setClassId(e.target.value); setSubject(""); })}>
            <option value="" disabled>Choose</option>
            {classes.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
        <label>Subject
          <select value={subject} disabled={!chosen} onChange={(e) => change(() => setSubject(e.target.value))}>
            <option value="" disabled>Choose</option>
            {chosen?.subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
      </div>
      {exam && classId && subject ? (
        // The key gives every sheet its own fresh page.
        <MarkSheet key={`${exam} ${classId} ${subject}`} exam={exam} classroom={classId} subject={subject} onUnsaved={onUnsaved} />
      ) : (
        <p className="muted none">Choose an exam, a class and a subject.</p>
      )}
    </section>
  );
}
