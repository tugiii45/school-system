import { useEffect, useState } from "react";
import { api } from "../api";
import { Modal } from "../Modal";
import type { ReminderPlan } from "../types";
import { plural } from "../useApi";

// The bursar sees who would get a fee reminder, and reads an example, before anything is sent.
export default function Reminders({ learners, onClose }: { learners: number[]; onClose: () => void }) {
  const [chosen] = useState(learners); // the list as it was when the button was clicked
  const [plan, setPlan] = useState<ReminderPlan | null>(null);
  const [sent, setSent] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<ReminderPlan>("/sms/reminders/", "POST", { learners: chosen, preview: true })
      .then(setPlan)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load."));
  }, [chosen]);

  async function send() {
    setBusy(true);
    setError("");
    try {
      setSent((await api<{ sent: number }>("/sms/reminders/", "POST", { learners: chosen })).sent);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send.");
    } finally {
      setBusy(false);
    }
  }

  const left = plan && [
    plan.reminded > 0 && `${plural(plan.reminded, "learner")} left out: reminded in the last 24 hours.`,
    plan.no_phone > 0 && `${plural(plan.no_phone, "learner")} left out: no parent with a correct phone number.`,
  ].filter(Boolean);

  return (
    <Modal title="Send fee reminders" onClose={onClose}>
      {error && <p className="error" role="alert">{error}</p>}
      {!plan && !error && <p className="muted">Counting...</p>}
      {sent !== null && (
        <p role="status">
          {plan?.mode === "practice" ? `Practice mode: ${plural(sent, "message")} saved, and no real SMS sent.` : `${plural(sent, "message")} on the way.`}{" "}
          The administrator can see each one on the SMS page.
        </p>
      )}
      {plan && sent === null && (
        <>
          {plan.messages > 0
            ? <p><strong>{plural(plan.messages, "SMS message")}</strong> to the parents of {plural(plan.learners, "learner")} on this list.</p>
            : <p>There is nobody to remind now.</p>}
          {plan.example && <p className="answer">{plan.example}</p>}
          {left?.map((text) => <p key={String(text)} className="muted">{text}</p>)}
          {plan.mode === "practice" && plan.messages > 0 && <p className="warning">Practice mode: no real SMS will be sent.</p>}
          {plan.mode === "sandbox" && plan.messages > 0 && <p className="warning">Sandbox: these go to the pretend phone, not to parents.</p>}
          {plan.mode === "test" && plan.messages > 0 && <p className="warning">Test mode: these go to the test phone, not to parents.</p>}
        </>
      )}
      <div className="actions">
        <button className="secondary" onClick={onClose}>{sent === null && plan?.messages ? "Cancel" : "Close"}</button>
        {sent === null && plan !== null && plan.messages > 0 && (
          <button className="primary" disabled={busy} onClick={() => void send()}>{busy ? "Sending..." : `Send ${plan.messages}`}</button>
        )}
      </div>
    </Modal>
  );
}
