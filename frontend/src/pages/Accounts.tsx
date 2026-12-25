import { useState } from "react";
import { api } from "../api";
import { PdfButton } from "../homework";
import { FormModal } from "../Modal";
import type { AccountDetail, FeeAccount, Term } from "../types";
import { money, plural, today, useApi } from "../useApi";
import Ledger, { balanceWords } from "./Ledger";
import Reminders from "./Reminders";

type Props = { canWrite: boolean; owingOnly?: boolean };

// Every learner's balance. The same page serves Learner Accounts, Arrears and the
// administrator's Fees page, where nothing can be changed.
export default function Accounts({ canWrite, owingOnly = false }: Props) {
  const accounts = useApi<FeeAccount[]>("/fees/accounts/");
  const [search, setSearch] = useState("");
  const [room, setRoom] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);
  const [reminding, setReminding] = useState(false);

  const rooms = [...new Set(accounts.data?.map((a) => a.classroom_name).filter(Boolean))];
  const words = search.trim().toLowerCase();
  const shown = (accounts.data ?? [])
    .filter(
      (a) =>
        (!owingOnly || Number(a.balance) > 0) &&
        (!room || a.classroom_name === room) &&
        `${a.name} ${a.admission_number}`.toLowerCase().includes(words),
    )
    .sort((a, b) => (owingOnly ? Number(b.balance) - Number(a.balance) : 0));
  const open = accounts.data?.find((a) => a.id === openId);

  if (open) {
    return <AccountPage account={open} canWrite={canWrite} onBack={() => setOpenId(null)} onChanged={accounts.reload} />;
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>{owingOnly ? `${plural(shown.length, "learner")} owing ${money(shown.reduce((s, a) => s + Number(a.balance), 0))}` : plural(shown.length, "learner")}</h2>
        {owingOnly && canWrite && <button className="primary" disabled={shown.length === 0} onClick={() => setReminding(true)}>Send SMS reminders</button>}
      </div>
      <div className="filters">
        <input type="search" aria-label="Search learners" placeholder="Name or admission number" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Class" value={room} onChange={(e) => setRoom(e.target.value)}>
          <option value="">All classes</option>
          {rooms.map((r) => <option key={r}>{r}</option>)}
        </select>
      </div>
      {accounts.error && <p className="error" role="alert">{accounts.error}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Adm. No.</th><th>Learner</th><th>Class</th>{owingOnly ? <th>Parents' phones</th> : <><th className="number">Charged</th><th className="number">Paid</th></>}<th className="number">Balance</th><th><span className="hidden">Actions</span></th></tr>
          </thead>
          <tbody>
            {shown.map((a) => (
              <tr key={a.id}>
                <td>{a.admission_number}</td>
                <td>{a.name} {a.status !== "active" && <span className="badge amber">Left</span>}</td>
                <td>{a.classroom_name || "–"}</td>
                {owingOnly
                  ? <td>{a.phones.length ? a.phones.map((p) => <a key={p} href={`tel:${p}`}>{p} </a>) : <span className="muted">None</span>}</td>
                  : <><td className="number">{money(a.charged)}</td><td className="number">{money(a.paid)}</td></>}
                <td className="number"><strong className={Number(a.balance) > 0 ? "text-red" : "text-green"}>{money(a.balance)}</strong></td>
                <td className="row-actions"><button className="link" onClick={() => setOpenId(a.id)} aria-label={`Open ${a.name}`}>Open</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {accounts.data && shown.length === 0 && <p className="muted none">{owingOnly ? "Nobody owes anything." : "No learners to show."}</p>}
      {reminding && <Reminders learners={shown.map((a) => a.id)} onClose={() => setReminding(false)} />}
    </section>
  );
}

type PageProps = { account: FeeAccount; canWrite: boolean; onBack: () => void; onChanged: () => Promise<void> };

function AccountPage({ account: a, canWrite, onBack, onChanged }: PageProps) {
  const detail = useApi<AccountDetail>(`/fees/accounts/${a.id}/`);
  const terms = useApi<Term[]>("/terms/");
  const [adding, setAdding] = useState<"payment" | "charge" | null>(null);

  async function save(values: Record<string, string>) {
    if (adding === "payment") await api("/fees/payments/", "POST", { ...values, learner: a.id });
    else await api(`/fees/accounts/${a.id}/`, "POST", values);
    await Promise.all([detail.reload(), onChanged()]);
  }

  return (
    <section className="card">
      <button className="link back" onClick={onBack}>← Back to the list</button>
      <div className="fee-top">
        <div>
          <h2>{a.name}</h2>
          <p className="muted">{a.admission_number} · {a.classroom_name || "No class"}</p>
        </div>
        {detail.data && (
          <div>
            <p className="big-money">{money(Math.abs(Number(detail.data.balance)))}</p>
            <p className="muted">{balanceWords(detail.data.balance)}</p>
          </div>
        )}
      </div>
      <div className="buttons">
        {canWrite && <button className="primary" onClick={() => setAdding("payment")}>Record payment</button>}
        {canWrite && <button className="secondary" disabled={!terms.data?.length} onClick={() => setAdding("charge")}>Add discount or charge</button>}
        <PdfButton path={`/fees/accounts/${a.id}/pdf/`} label="Fee statement (PDF)" />
      </div>
      {detail.error && <p className="error" role="alert">{detail.error}</p>}
      {detail.data && <div className="report-comment"><Ledger entries={detail.data.entries} /></div>}

      {adding === "payment" && (
        <FormModal title={`Payment for ${a.name}`} onClose={() => setAdding(null)} onSave={save}>
          <label>Amount (KES)<input name="amount" type="number" min={1} step="0.01" required /></label>
          <label>Paid by
            <select name="method" defaultValue="cash">
              <option value="cash">Cash</option>
              <option value="bank">Bank</option>
              <option value="mpesa">M-Pesa</option>
            </select>
          </label>
          <label>M-Pesa code or bank slip number<input name="reference" maxLength={40} placeholder="Not needed for cash" /></label>
          <label>Date paid<input name="paid_on" type="date" max={today()} defaultValue={today()} required /></label>
        </FormModal>
      )}
      {adding === "charge" && (
        <FormModal title={`Discount or charge for ${a.name}`} onClose={() => setAdding(null)} onSave={save}>
          <label>Type
            <select name="kind" defaultValue="discount">
              <option value="discount">Discount or bursary</option>
              <option value="extra">Extra charge</option>
            </select>
          </label>
          <label>Term
            <select name="term" defaultValue={terms.data?.find((t) => t.is_current)?.id}>
              {terms.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </label>
          <label>What is it for?<input name="name" maxLength={100} placeholder="County bursary" required /></label>
          <label>Amount (KES)<input name="amount" type="number" min={1} step="0.01" required /></label>
          <p className="wide muted">This can't be edited later. A mistake is put right by adding the opposite.</p>
        </FormModal>
      )}
    </section>
  );
}
