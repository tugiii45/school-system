import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { Classroom, Learner } from "../types";
import { plural, today, useApi } from "../useApi";
import LearnerParents from "./LearnerParents";

export default function Learners() {
  const learners = useApi<Learner[]>("/learners/");
  const classes = useApi<Classroom[]>("/classes/");
  const [search, setSearch] = useState("");
  const [classId, setClassId] = useState("");
  const [status, setStatus] = useState("active");
  const [editing, setEditing] = useState<Learner | "new" | null>(null);
  const [parentsOf, setParentsOf] = useState<number | null>(null);

  const words = search.trim().toLowerCase();
  const shown = (learners.data ?? []).filter(
    (l) =>
      (!status || l.status === status) &&
      (!classId || String(l.classroom) === classId) &&
      `${l.full_name} ${l.admission_number}`.toLowerCase().includes(words),
  );
  const current = editing === "new" ? null : editing;
  const parentsLearner = learners.data?.find((l) => l.id === parentsOf);

  async function save(values: Record<string, string>) {
    const body = {
      ...values,
      classroom: values.classroom || null,
      date_of_birth: values.date_of_birth || null,
    };
    if (current) await api(`/learners/${current.id}/`, "PATCH", body);
    else await api("/learners/", "POST", body);
    await learners.reload();
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>{learners.data ? plural(shown.length, "learner") : "Learners"}</h2>
        <button className="primary" disabled={!classes.data} onClick={() => setEditing("new")}>Add learner</button>
      </div>
      <div className="filters">
        <input type="search" aria-label="Search learners" placeholder="Name or admission number" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Class" value={classId} onChange={(e) => setClassId(e.target.value)}>
          <option value="">All classes</option>
          {classes.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="active">Active</option>
          <option value="transferred">Transferred</option>
          <option value="completed">Completed</option>
          <option value="">Any status</option>
        </select>
      </div>
      {learners.error && <p className="error" role="alert">{learners.error}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Adm. No.</th><th>Name</th><th>Class</th><th>Parents</th><th>Consent</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {shown.map((l) => (
              <tr key={l.id}>
                <td>{l.admission_number}</td>
                <td>{l.full_name}</td>
                <td>{l.classroom_name || <span className="muted">No class</span>}</td>
                <td>{l.guardianships.map((g) => g.parent_name).join(", ") || <span className="muted">None linked</span>}</td>
                <td>
                  {l.guardianships.some((g) => g.consent_at)
                    ? <span className="badge green">Given</span>
                    : <span className="badge amber">Waiting</span>}
                </td>
                <td className="row-actions">
                  <button className="link" onClick={() => setParentsOf(l.id)} aria-label={`Parents of ${l.full_name}`}>Parents</button>
                  <button className="link" disabled={!classes.data} onClick={() => setEditing(l)} aria-label={`Edit ${l.full_name}`}>Edit</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {learners.data && shown.length === 0 && <p className="muted none">No learners to show.</p>}

      {editing && (
        <FormModal title={current ? "Edit learner" : "Add learner"} onClose={() => setEditing(null)} onSave={save}>
          <label>First name<input name="first_name" defaultValue={current?.first_name} maxLength={60} required /></label>
          <label>Middle name<input name="middle_name" defaultValue={current?.middle_name} maxLength={60} /></label>
          <label>Last name<input name="last_name" defaultValue={current?.last_name} maxLength={60} required /></label>
          <label>Admission number<input name="admission_number" defaultValue={current?.admission_number} maxLength={20} required /></label>
          <label>Gender
            <select name="gender" defaultValue={current?.gender ?? ""} required>
              <option value="" disabled>Choose</option>
              <option value="F">Female</option>
              <option value="M">Male</option>
            </select>
          </label>
          <label>Date of birth<input name="date_of_birth" type="date" max={today()} defaultValue={current?.date_of_birth ?? ""} /></label>
          <label>Class
            <select name="classroom" defaultValue={current?.classroom ?? ""}>
              <option value="">No class yet</option>
              {classes.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
          <label>KEMIS number (UPI)<input name="kemis_number" defaultValue={current?.kemis_number} maxLength={30} /></label>
          <label>Admitted on<input name="admitted_on" type="date" defaultValue={current?.admitted_on ?? today()} required /></label>
          <label>Status
            <select name="status" defaultValue={current?.status ?? "active"}>
              <option value="active">Active</option>
              <option value="transferred">Transferred</option>
              <option value="completed">Completed</option>
            </select>
          </label>
        </FormModal>
      )}
      {parentsLearner && (
        <LearnerParents learner={parentsLearner} onChange={learners.reload} onClose={() => setParentsOf(null)} />
      )}
    </section>
  );
}
