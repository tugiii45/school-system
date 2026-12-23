import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { Account, Classroom, Subject } from "../types";
import { plural, useApi } from "../useApi";

const grades = [
  { value: -1, label: "PP1" },
  { value: 0, label: "PP2" },
  ...Array.from({ length: 12 }, (_, i) => ({ value: i + 1, label: `Grade ${i + 1}` })),
];

// What is open: a form for a new stream (with its grade), or one existing stream.
type Editing = { stream: Classroom | null; grade: number };

export default function Classes() {
  const classes = useApi<Classroom[]>("/classes/");
  const users = useApi<Account[]>("/users/");
  const subjects = useApi<Subject[]>("/subjects/");
  const [editing, setEditing] = useState<Editing | null>(null);
  const [teaching, setTeaching] = useState<Classroom | null>(null);
  const [error, setError] = useState("");

  const current = editing?.stream;
  const teachers = (users.data ?? []).filter((u) => u.role === "teacher" && u.is_active);
  const teacherOptions = teachers.map((t) => (
    <option key={t.id} value={t.id}>{`${t.first_name} ${t.last_name}`.trim() || t.username}</option>
  ));
  const ready = Boolean(classes.data && users.data && subjects.data);
  const used = grades.filter((g) => classes.data?.some((c) => c.grade === g.value));

  async function save(values: Record<string, string>) {
    const body = { ...values, class_teacher: values.class_teacher || null };
    if (current) await api(`/classes/${current.id}/`, "PATCH", body);
    else await api("/classes/", "POST", body);
    await classes.reload();
  }

  // The form has one list for each subject. Send only the subjects with a teacher.
  async function saveTeachers(values: Record<string, string>) {
    const rows = Object.entries(values)
      .filter(([, teacher]) => teacher)
      .map(([subject, teacher]) => ({ subject, teacher }));
    await api(`/classes/${teaching?.id}/subject-teachers/`, "PUT", rows);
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

  const problem = error || classes.error || users.error || subjects.error;

  return (
    <>
      <div className="page-head">
        <p className="muted">Each stream has its own class teacher, subject teachers and learners.</p>
        <button className="primary" disabled={!ready} onClick={() => setEditing({ stream: null, grade: 1 })}>Add class</button>
      </div>
      {problem && <p className="error" role="alert">{problem}</p>}
      {classes.data?.length === 0 && <section className="card"><p className="muted none">No classes yet. Add the first one.</p></section>}

      {used.map((g) => {
        const streams = classes.data?.filter((c) => c.grade === g.value) ?? [];
        return (
          <section className="card" key={g.value}>
            <div className="card-head">
              <h2>{g.label} <span className="muted">({plural(streams.length, "stream")})</span></h2>
              <button className="secondary" disabled={!ready} onClick={() => setEditing({ stream: null, grade: g.value })} aria-label={`Add stream to ${g.label}`}>
                Add stream
              </button>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Stream</th><th>Class teacher</th><th>Subject teachers</th><th>Learners</th><th><span className="hidden">Actions</span></th></tr>
                </thead>
                <tbody>
                  {streams.map((c) => (
                    <tr key={c.id}>
                      <td>{c.stream || <span className="muted">No name</span>}</td>
                      <td>{c.class_teacher_name || <span className="badge amber">Not set</span>}</td>
                      <td className="wrap">
                        {c.subject_teachers.map((s) => (
                          <div key={s.subject}>{s.subject_name}: {s.teacher_name}</div>
                        ))}
                        {c.subject_teachers.length === 0 && <span className="muted">None</span>}
                      </td>
                      <td>{c.learner_count}</td>
                      <td className="row-actions">
                        <button className="link" disabled={!ready} onClick={() => setTeaching(c)} aria-label={`Subject teachers of ${c.name}`}>Subject teachers</button>
                        <button className="link" disabled={!ready} onClick={() => setEditing({ stream: c, grade: c.grade })} aria-label={`Edit ${c.name}`}>Edit</button>
                        <button className="link danger" onClick={() => void remove(c)} aria-label={`Delete ${c.name}`}>Delete</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}

      {editing && (
        <FormModal title={current ? `Edit ${current.name}` : "Add a class or stream"} onClose={() => setEditing(null)} onSave={save}>
          <label>Grade
            <select name="grade" defaultValue={editing.grade}>
              {grades.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}
            </select>
          </label>
          <label>Stream (empty if there is only one)
            <input name="stream" defaultValue={current?.stream} maxLength={30} placeholder="East" />
          </label>
          <label>Class teacher
            <select name="class_teacher" defaultValue={current?.class_teacher ?? ""}>
              <option value="">Not set</option>
              {teacherOptions}
            </select>
          </label>
        </FormModal>
      )}

      {teaching && (
        <FormModal title={`Subject teachers of ${teaching.name}`} onClose={() => setTeaching(null)} onSave={saveTeachers}>
          <p className="wide muted">
            {teaching.class_teacher_name || "The class teacher"} can already set and mark every subject here.
            Choose a teacher only for subjects someone else teaches.
          </p>
          {subjects.data?.map((s) => (
            <label key={s.id}>{s.name}
              <select name={String(s.id)} defaultValue={teaching.subject_teachers.find((t) => t.subject === s.id)?.teacher ?? ""}>
                <option value="">Class teacher</option>
                {teacherOptions}
              </select>
            </label>
          ))}
        </FormModal>
      )}
    </>
  );
}
