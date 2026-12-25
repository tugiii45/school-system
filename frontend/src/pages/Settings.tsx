import { useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { School, Term } from "../types";
import { formatDate, useApi } from "../useApi";
import Levels from "./Levels";
import Logo from "./Logo";
import Subjects from "./Subjects";

export default function Settings({ onRename }: { onRename: (name: string) => void }) {
  const school = useApi<School>("/school/");
  const terms = useApi<Term[]>("/terms/");
  const [editingSchool, setEditingSchool] = useState(false);
  const [editing, setEditing] = useState<Term | "new" | null>(null);
  const current = editing === "new" ? null : editing;

  async function saveSchool(values: Record<string, string>) {
    const saved = await api<School>("/school/", "PATCH", values);
    await school.reload();
    onRename(saved.name);
  }

  async function saveTerm(values: Record<string, string>) {
    if (current) await api(`/terms/${current.id}/`, "PATCH", values);
    else await api("/terms/", "POST", values);
    await terms.reload();
  }

  return (
    <>
      {(school.error || terms.error) && <p className="error" role="alert">{school.error || terms.error}</p>}
      <section className="card">
        <div className="card-head">
          <h2>School details</h2>
          <button className="primary" disabled={!school.data} onClick={() => setEditingSchool(true)}>Edit</button>
        </div>
        {school.data && (
          <dl>
            <dt>Name</dt><dd>{school.data.name}</dd>
            <dt>Phone</dt><dd>{school.data.phone || "Not set"}</dd>
            <dt>Email</dt><dd>{school.data.email || "Not set"}</dd>
            <dt>Address</dt><dd>{school.data.address || "Not set"}</dd>
            <dt>Motto</dt><dd>{school.data.motto || "Not set"}</dd>
            <dt>How to pay fees</dt><dd className="notice-body">{school.data.payment_details || "Not set"}</dd>
          </dl>
        )}
        {school.data && <Logo hasLogo={school.data.has_logo} onChange={school.reload} />}
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Terms</h2>
          <button className="primary" onClick={() => setEditing("new")}>Add term</button>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Term</th><th>Starts</th><th>Ends</th><th><span className="hidden">Actions</span></th></tr></thead>
            <tbody>
              {terms.data?.map((t) => (
                <tr key={t.id}>
                  <td>{t.name} {t.is_current && <span className="badge green">Now</span>}</td>
                  <td>{formatDate(t.start_date)}</td>
                  <td>{formatDate(t.end_date)}</td>
                  <td className="row-actions"><button className="link" onClick={() => setEditing(t)} aria-label={`Edit ${t.name}`}>Edit</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {terms.data?.length === 0 && <p className="muted none">No terms yet.</p>}
      </section>

      <Levels />
      <Subjects />

      {editingSchool && school.data && (
        <FormModal title="School details" onClose={() => setEditingSchool(false)} onSave={saveSchool}>
          <label>Name<input name="name" defaultValue={school.data.name} maxLength={120} required /></label>
          <label>Phone<input name="phone" type="tel" defaultValue={school.data.phone} maxLength={20} /></label>
          <label>Email<input name="email" type="email" defaultValue={school.data.email} /></label>
          <label>Address<input name="address" defaultValue={school.data.address} maxLength={200} /></label>
          <label className="wide">Motto<input name="motto" defaultValue={school.data.motto} maxLength={120} /></label>
          <label className="wide">How to pay fees
            <textarea name="payment_details" rows={4} maxLength={400} defaultValue={school.data.payment_details} placeholder={"Bank: ...\nAccount name: ...\nAccount number: ..."} />
            <small className="muted">One line each. Fee statements show this to parents who have a balance.</small>
          </label>
        </FormModal>
      )}
      {editing && (
        <FormModal title={current ? "Edit term" : "Add term"} onClose={() => setEditing(null)} onSave={saveTerm}>
          <label>Year<input name="year" type="number" min={2020} max={2100} defaultValue={current?.year ?? new Date().getFullYear()} required /></label>
          <label>Term
            <select name="number" defaultValue={current?.number ?? 1}>
              <option value={1}>Term 1</option>
              <option value={2}>Term 2</option>
              <option value={3}>Term 3</option>
            </select>
          </label>
          <label>Starts<input name="start_date" type="date" defaultValue={current?.start_date} required /></label>
          <label>Ends<input name="end_date" type="date" defaultValue={current?.end_date} required /></label>
        </FormModal>
      )}
    </>
  );
}
