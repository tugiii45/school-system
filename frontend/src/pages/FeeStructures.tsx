import { useState } from "react";
import { api } from "../api";
import { grades } from "../grades";
import { FormModal } from "../Modal";
import type { FeeItem, Term } from "../types";
import { money, plural, useApi } from "../useApi";

// What each grade pays in a term, and the button that charges the learners.
export default function FeeStructures() {
  const terms = useApi<Term[]>("/terms/");
  const items = useApi<FeeItem[]>("/fees/items/");
  const [termId, setTermId] = useState("");
  const [editing, setEditing] = useState<{ grade: number; item: FeeItem | null } | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const term = termId || String((terms.data?.find((t) => t.is_current) ?? terms.data?.[0])?.id ?? "");
  const termName = terms.data?.find((t) => String(t.id) === term)?.name;
  const shown = (items.data ?? []).filter((i) => String(i.term) === term);
  const used = grades.filter((g) => shown.some((i) => i.grade === g.value));

  async function save(values: Record<string, string>) {
    const { item } = editing ?? {};
    if (item) await api(`/fees/items/${item.id}/`, "PATCH", values);
    else await api("/fees/items/", "POST", { ...values, term });
    await items.reload();
  }

  async function run(action: () => Promise<string>) {
    setError("");
    setMessage("");
    try {
      setMessage(await action());
      await items.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  function bill(grade: { value: number; label: string }, total: number) {
    if (!window.confirm(`Charge every active learner in ${grade.label} ${money(total)} for ${termName}? Learners already charged are skipped.`)) return;
    void run(async () => {
      const { billed } = await api<{ billed: number }>("/fees/bill/", "POST", { term, grade: grade.value });
      return billed ? `${plural(billed, "learner")} in ${grade.label} charged.` : `Everyone in ${grade.label} was already charged.`;
    });
  }

  if (terms.data?.length === 0) {
    return <section className="card empty"><h2>No terms yet</h2><p className="muted">Ask the administrator to add the terms in School Settings.</p></section>;
  }

  return (
    <>
      <div className="page-head">
        <div className="pickers">
          <label>Term
            <select value={term} onChange={(e) => setTermId(e.target.value)}>
              {terms.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </label>
        </div>
        <button className="primary" disabled={!term} onClick={() => setEditing({ grade: 1, item: null })}>Add fee</button>
      </div>
      {(error || terms.error || items.error) && <p className="error" role="alert">{error || terms.error || items.error}</p>}
      {message && <p className="alert good-news" role="status">{message}</p>}
      {items.data && used.length === 0 && (
        <section className="card"><p className="muted none">No fees for this term yet. Add the first one, such as Tuition.</p></section>
      )}
      {used.map((g) => {
        const list = shown.filter((i) => i.grade === g.value);
        const total = list.reduce((sum, i) => sum + Number(i.amount), 0);
        return (
          <section className="card" key={g.value}>
            <div className="card-head">
              <h2>{g.label}</h2>
              <div className="buttons">
                <button className="secondary" onClick={() => setEditing({ grade: g.value, item: null })} aria-label={`Add fee to ${g.label}`}>Add fee</button>
                <button className="primary" onClick={() => bill(g, total)} aria-label={`Charge ${g.label}`}>Charge learners</button>
              </div>
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Fee</th><th className="number">Amount</th><th>Charged</th><th><span className="hidden">Actions</span></th></tr></thead>
                <tbody>
                  {list.map((i) => (
                    <tr key={i.id}>
                      <td>{i.name}</td>
                      <td className="number">{money(i.amount)}</td>
                      <td><span className={`badge ${i.is_billed ? "green" : "amber"}`}>{i.is_billed ? "Yes" : "Not yet"}</span></td>
                      <td className="row-actions">
                        {!i.is_billed && (
                          <>
                            <button className="link" onClick={() => setEditing({ grade: g.value, item: i })} aria-label={`Edit ${i.name}, ${g.label}`}>Edit</button>
                            <button
                              className="link danger"
                              aria-label={`Delete ${i.name}, ${g.label}`}
                              onClick={() => {
                                if (window.confirm(`Delete ${i.name}?`)) void run(async () => { await api(`/fees/items/${i.id}/`, "DELETE"); return ""; });
                              }}
                            >
                              Delete
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                  <tr className="total"><td>Total</td><td className="number">{money(total)}</td><td /><td /></tr>
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
      {editing && (
        <FormModal title={editing.item ? "Edit fee" : "Add fee"} onClose={() => setEditing(null)} onSave={save}>
          <label>Grade
            <select name="grade" defaultValue={editing.grade}>
              {grades.map((g) => <option key={g.value} value={g.value}>{g.label}</option>)}
            </select>
          </label>
          <label>Name<input name="name" defaultValue={editing.item?.name} maxLength={60} placeholder="Tuition" required /></label>
          <label>Amount (KES)<input name="amount" type="number" min={1} step="0.01" defaultValue={editing.item?.amount} required /></label>
        </FormModal>
      )}
    </>
  );
}
