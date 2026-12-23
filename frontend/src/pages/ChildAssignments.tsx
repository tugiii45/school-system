import { useState } from "react";
import { api, enterStudentView } from "../api";
import { homeworkStatus, Marks, PdfButton } from "../homework";
import { FormModal } from "../Modal";
import { StreakLine } from "../Streak";
import type { ChildHomework } from "../types";
import { formatDate, useApi } from "../useApi";

// The parent's page: follow homework, set the PIN, and open the student view.
export default function ChildAssignments({ onStudentView }: { onStudentView: () => void }) {
  const children = useApi<ChildHomework[]>("/assignments/children/");
  const [asking, setAsking] = useState<{ child: ChildHomework; to: "open" | "choose" } | null>(null);

  async function sendPin(values: Record<string, string>) {
    if (!asking) return;
    if (asking.to === "open") {
      await enterStudentView(asking.child.id, values.pin);
      onStudentView();
    } else {
      await api(`/student/children/${asking.child.id}/pin/`, "POST", values);
      await children.reload();
    }
  }

  return (
    <>
      {children.error && <p className="error" role="alert">{children.error}</p>}
      {children.data?.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      {children.data?.map((c) => (
        <section className="card" key={c.id}>
          <div className="card-head">
            <h2>{c.name}</h2>
            {c.is_active && c.has_consent && (
              <div className="row-actions">
                <button className={c.has_pin ? "link" : "primary"} onClick={() => setAsking({ child: c, to: "choose" })}>
                  {c.has_pin ? "Change PIN" : "Choose a PIN"}
                </button>
                {c.has_pin && (
                  <button className="primary" onClick={() => setAsking({ child: c, to: "open" })}>Open {c.first_name}'s view</button>
                )}
              </div>
            )}
          </div>
          {c.is_active && <StreakLine streak={c.streak} />}
          {c.is_active && !c.has_consent && (
            <p className="warning">
              To let {c.first_name} do homework here, first give consent on the <a href="#children">My Children</a> page.
            </p>
          )}
          {c.assignments.length === 0 && <p className="muted none">No homework yet.</p>}
          <ul className="child-homework">
            {c.assignments.map((h) => {
              const status = homeworkStatus(h);
              return (
                <li key={h.id}>
                  <details>
                    <summary>
                      <span><strong>{h.title}</strong> <small>{h.subject} · Due {formatDate(h.due_date)}</small></span>
                      <span className={`badge ${status.tone}`}>{status.label}</span>
                    </summary>
                    {h.instructions && <p className="notice-body instructions">{h.instructions}</p>}
                    {h.has_pdf && (
                      <div className="question-pdf"><PdfButton path={`/assignments/${h.id}/pdf/`} label="Open the questions (PDF)" /></div>
                    )}
                    {h.submission?.text && <p className="notice-body answer">{h.submission.text}</p>}
                    {h.submission?.has_pdf && <PdfButton path={`/assignments/submissions/${h.submission.id}/pdf/`} />}
                    {h.submission && <Marks submission={h.submission} max={h.max_marks} />}
                  </details>
                </li>
              );
            })}
          </ul>
        </section>
      ))}

      {asking && (
        <FormModal
          title={asking.to === "open" ? `Open ${asking.child.first_name}'s view` : `PIN for ${asking.child.first_name}`}
          onClose={() => setAsking(null)}
          onSave={sendPin}
        >
          <p className="wide muted">
            {asking.to === "open"
              ? "You will be logged out, so your child sees only their homework. Log in again when they finish."
              : "Choose 4 numbers your child can remember. Don't use your phone or M-Pesa PIN."}
          </p>
          <label>4-number PIN
            <input name="pin" type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} title="4 numbers" autoComplete="off" required />
          </label>
        </FormModal>
      )}
    </>
  );
}
