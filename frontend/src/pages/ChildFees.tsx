import { useEffect, useState } from "react";
import { api } from "../api";
import { PdfButton } from "../homework";
import { FormModal, Modal } from "../Modal";
import type { ChildFeesData, PromptStatus } from "../types";
import { money, useApi } from "../useApi";
import Ledger, { balanceWords } from "./Ledger";

type Child = ChildFeesData["children"][number];

export default function ChildFees() {
  const fees = useApi<ChildFeesData>("/fees/children/");
  const [paying, setPaying] = useState<Child | null>(null);
  const [prompt, setPrompt] = useState<PromptStatus | null>(null);
  const { data, reload } = fees;

  // A payment may have finished after the parent left the page. Ask once about each.
  const waiting = data?.children.flatMap((c) => c.waiting).join(",") ?? "";
  useEffect(() => {
    if (!waiting) return;
    void Promise.all(waiting.split(",").map((id) => api<PromptStatus>(`/fees/pay/${id}/`).catch(() => null)))
      .then((answers) => { if (answers.some((a) => a && a.status !== "pending")) void reload(); });
  }, [waiting, reload]);

  async function pay(values: Record<string, string>) {
    setPrompt(await api<PromptStatus>("/fees/pay/", "POST", { ...values, learner: paying?.id }));
  }

  return (
    <>
      {fees.error && <p className="error" role="alert">{fees.error}</p>}
      {data?.mpesa_ready && data.test_mode && (
        <p className="warning">Test mode: M-Pesa payments made here use Safaricom's test system. Don't use it to pay real fees.</p>
      )}
      {data?.children.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      {data?.children.map((c) => (
        <section className="card" key={c.id}>
          <div className="fee-top">
            <div>
              <h2>{c.name}</h2>
              <p className="muted">Admission number {c.admission_number}</p>
            </div>
            <div>
              <p className="big-money">{money(Math.abs(Number(c.balance)))}</p>
              <p className="muted">{balanceWords(c.balance)}</p>
            </div>
          </div>
          <div className="buttons">
            {data.mpesa_ready && <button className="primary" onClick={() => setPaying(c)}>Pay with M-Pesa</button>}
            <PdfButton path={`/fees/accounts/${c.id}/pdf/`} label="Fee statement (PDF)" />
          </div>
          {data.paybill && (
            <p className="answer">Or use the M-Pesa menu: Paybill <strong>{data.paybill}</strong>, account <strong>{c.admission_number}</strong>.</p>
          )}
          <div className="report-comment"><Ledger entries={c.entries} /></div>
        </section>
      ))}

      {paying && (
        <FormModal title={`Pay for ${paying.name}`} onClose={() => setPaying(null)} onSave={pay}>
          <label>Amount (KES)
            <input name="amount" type="number" min={1} max={250000} step={1} defaultValue={Number(paying.balance) > 0 ? Math.min(250000, Math.ceil(Number(paying.balance))) : ""} required />
          </label>
          <label>M-Pesa phone number<input name="phone" type="tel" defaultValue={data?.phone} placeholder="0712 345 678" required /></label>
          <p className="wide muted">A message appears on this phone. Type your M-Pesa PIN there, never on this website.</p>
        </FormModal>
      )}
      {prompt && <Waiting prompt={prompt} onUpdate={setPrompt} onPaid={reload} onClose={() => setPrompt(null)} />}
    </>
  );
}

type WaitingProps = {
  prompt: PromptStatus;
  onUpdate: (prompt: PromptStatus) => void;
  onPaid: () => Promise<void>;
  onClose: () => void;
};

// Asks Django every few seconds whether the parent has finished on their phone.
function Waiting({ prompt, onUpdate, onPaid, onClose }: WaitingProps) {
  const [tries, setTries] = useState(0);
  const givenUp = tries >= 24; // about two minutes

  useEffect(() => {
    if (prompt.status !== "pending" || givenUp) return;
    const timer = setTimeout(() => {
      api<PromptStatus>(`/fees/pay/${prompt.id}/`)
        .then((answer) => {
          onUpdate(answer);
          if (answer.status === "paid") void onPaid();
        })
        .catch(() => undefined) // no network for a moment, just try again
        .finally(() => setTries((n) => n + 1));
    }, 5000);
    return () => clearTimeout(timer);
  }, [prompt, tries, givenUp, onUpdate, onPaid]);

  return (
    <Modal title={prompt.status === "paid" ? "Payment received" : prompt.status === "failed" ? "Not paid" : "Check your phone"} onClose={onClose}>
      <div className="pay-wait" role="status">
        <p className="big-money">{money(prompt.amount)}</p>
        {prompt.status === "paid" && <p>Thank you. The balance has been updated.</p>}
        {prompt.status === "failed" && <p>{prompt.message || "The payment did not go through."} No payment was recorded, so you can try again.</p>}
        {prompt.status === "pending" && !givenUp && <p>Type your M-Pesa PIN on your phone. This page updates by itself.</p>}
        {prompt.status === "pending" && givenUp && (
          <p>M-Pesa has not answered yet. If you typed your PIN, <strong>don't pay again</strong>. Open this page again in a few minutes to see it.</p>
        )}
        {prompt.payment !== null && <PdfButton path={`/fees/payments/${prompt.payment}/pdf/`} label="Receipt (PDF)" />}
        <button className="secondary" onClick={onClose}>Close</button>
      </div>
    </Modal>
  );
}
