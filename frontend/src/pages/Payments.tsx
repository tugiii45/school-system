import { useEffect, useState } from "react";
import { api } from "../api";
import { PdfButton } from "../homework";
import { FormModal, Modal } from "../Modal";
import type { FeeAccount, Payment } from "../types";
import { formatDate, money, useApi } from "../useApi";

type Open = { payment: Payment; action: "details" | "assign" | "reverse" };

export default function Payments() {
  const [unmatchedOnly, setUnmatchedOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [asked, setAsked] = useState(""); // the search Django is working on
  const newest = useApi<Payment[]>(`/fees/payments/?search=${encodeURIComponent(asked)}`);
  const unmatched = useApi<Payment[]>("/fees/payments/?unmatched=1");
  const [open, setOpen] = useState<Open | null>(null);

  // Ask Django when the typing stops, not after every letter.
  useEffect(() => {
    const timer = setTimeout(() => setAsked(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);

  const payments = unmatchedOnly ? unmatched : newest;
  const waiting = unmatched.data ?? [];
  const words = search.trim().toLowerCase();
  const shown = unmatchedOnly
    ? waiting.filter((p) => `${p.reference} ${p.receipt_number} ${p.payer} ${p.account_typed}`.toLowerCase().includes(words))
    : newest.data ?? [];
  const reload = async () => { await Promise.all([newest.reload(), unmatched.reload()]); };
  const close = () => setOpen(null);

  return (
    <section className="card">
      <div className="card-head"><h2>Payments</h2></div>
      {waiting.length > 0 && !unmatchedOnly && (
        <p className="warning">
          {waiting.length === 1 ? "1 payment has" : `${waiting.length} payments have`} no learner yet.{" "}
          <button className="link" onClick={() => setUnmatchedOnly(true)}>Show unmatched</button>
        </p>
      )}
      <div className="filters report-comment">
        <input type="search" aria-label="Search payments" placeholder="Name, M-Pesa code or receipt" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Which payments" value={unmatchedOnly ? "unmatched" : "all"} onChange={(e) => setUnmatchedOnly(e.target.value === "unmatched")}>
          <option value="all">All payments</option>
          <option value="unmatched">Unmatched only</option>
        </select>
      </div>
      {payments.error && <p className="error" role="alert">{payments.error}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Date</th><th>Learner</th><th>Paid by</th><th>Reference</th><th className="number">Amount</th><th><span className="hidden">Actions</span></th></tr></thead>
          <tbody>
            {shown.map((p) => (
              <tr key={p.id} className={p.reversed_at ? "reversed" : ""}>
                <td>{formatDate(p.paid_at)}</td>
                <td>{p.learner_name || <span className="badge red">Unmatched: typed "{p.account_typed}"</span>}</td>
                <td>{p.method_name} {p.is_test && <span className="badge purple">Test</span>} {p.reversed_at && <span className="badge red">Reversed</span>}</td>
                <td>{p.reference || "–"}</td>
                <td className="number">{money(p.amount)}</td>
                <td className="row-actions">
                  {p.learner === null && !p.reversed_at && (
                    <button className="link" onClick={() => setOpen({ payment: p, action: "assign" })} aria-label={`Match ${p.receipt_number}`}>Match</button>
                  )}
                  <button className="link" onClick={() => setOpen({ payment: p, action: "details" })} aria-label={`Details of ${p.receipt_number}`}>Details</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!unmatchedOnly && shown.length >= 300 && <p className="muted none">These are the newest 300. Search to find older ones.</p>}
      {payments.data && shown.length === 0 && (
        <p className="muted none">{words ? "No payment found." : unmatchedOnly ? "Every payment is matched." : "No payments yet. Record one from a learner's account."}</p>
      )}

      {open?.action === "details" && (
        <Modal title={`${open.payment.receipt_number}: ${money(open.payment.amount)}`} onClose={close}>
          <ul className="log">
            {open.payment.payer && <li>Paid by {open.payment.payer}</li>}
            {open.payment.account_typed && <li>Account typed: {open.payment.account_typed}</li>}
            {open.payment.log.map((l, i) => <li key={i}>{formatDate(l.at)}: {l.text}{l.by && ` (${l.by})`}</li>)}
          </ul>
          <div className="buttons report-comment">
            <PdfButton path={`/fees/payments/${open.payment.id}/pdf/`} label="Receipt (PDF)" />
            {!open.payment.reversed_at && open.payment.learner !== null && (
              <button className="secondary" onClick={() => setOpen({ ...open, action: "assign" })}>Move to another learner</button>
            )}
            {!open.payment.reversed_at && <button className="link danger" onClick={() => setOpen({ ...open, action: "reverse" })}>Reverse</button>}
          </div>
          <div className="actions"><button className="secondary" onClick={close}>Close</button></div>
        </Modal>
      )}
      {open?.action === "assign" && <Assign payment={open.payment} onClose={close} onSaved={reload} />}
      {open?.action === "reverse" && (
        <FormModal
          title={`Reverse ${open.payment.receipt_number}`}
          onClose={close}
          onSave={async (values) => {
            await api(`/fees/payments/${open.payment.id}/reverse/`, "POST", values);
            await reload();
          }}
        >
          <p className="wide muted">The payment stays on record but stops counting. This doesn't send any money back to the parent.</p>
          <label className="wide">Reason<input name="reason" maxLength={200} required /></label>
        </FormModal>
      )}
    </section>
  );
}

function Assign({ payment: p, onClose, onSaved }: { payment: Payment; onClose: () => void; onSaved: () => Promise<void> }) {
  const learners = useApi<FeeAccount[]>("/fees/accounts/");
  const [search, setSearch] = useState("");
  const [chosen, setChosen] = useState<number | null>(null);
  const words = search.trim().toLowerCase();
  const found = words
    ? (learners.data ?? []).filter((l) => `${l.name} ${l.admission_number}`.toLowerCase().includes(words)).slice(0, 8)
    : [];

  return (
    <FormModal
      title={`Who is this ${money(p.amount)} for?`}
      onClose={onClose}
      onSave={async (values) => {
        if (chosen === null) throw new Error("Choose a learner.");
        await api(`/fees/payments/${p.id}/assign/`, "POST", { learner: chosen, reason: values.reason ?? "" });
        await onSaved();
      }}
    >
      <p className="wide muted">
        {p.learner === null ? `The payer typed "${p.account_typed}".` : `Now with ${p.learner_name}.`} {p.payer && `Paid by ${p.payer}.`}
      </p>
      <label className="wide">Find the learner
        <input type="search" value={search} placeholder="Name or admission number" onChange={(e) => { setSearch(e.target.value); setChosen(null); }} />
      </label>
      <div className="wide found">
        {found.map((l) => (
          <button type="button" key={l.id} aria-pressed={chosen === l.id} onClick={() => setChosen(l.id)}>
            {l.name} · {l.admission_number} · {l.classroom_name || "No class"}
          </button>
        ))}
        {words && learners.data && found.length === 0 && <p className="muted">Nobody found.</p>}
      </div>
      {p.learner !== null && <label className="wide">Why are you moving it?<input name="reason" maxLength={150} required /></label>}
    </FormModal>
  );
}
