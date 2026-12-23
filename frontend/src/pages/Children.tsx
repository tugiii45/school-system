import { useState } from "react";
import { api } from "../api";
import type { Child } from "../types";
import { formatDate, useApi } from "../useApi";

export default function Children() {
  const children = useApi<Child[]>("/children/");
  const [error, setError] = useState("");

  async function setConsent(child: Child, agree: boolean) {
    setError("");
    try {
      await api(`/children/${child.id}/consent/`, "POST", { agree });
      await children.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  return (
    <>
      {(error || children.error) && <p className="error" role="alert">{error || children.error}</p>}
      {children.data?.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      <div className="children">
        {children.data?.map((c) => (
          <section className="card" key={c.id}>
            <div className="child-head">
              <span className="avatar">{c.full_name.charAt(0)}</span>
              <div>
                <h2>{c.full_name}</h2>
                <p className="muted">{c.classroom_name || "No class yet"}</p>
              </div>
            </div>
            <dl>
              <dt>Admission number</dt><dd>{c.admission_number}</dd>
              <dt>Class teacher</dt><dd>{c.class_teacher_name || "Not set"}</dd>
              <dt>Status</dt><dd>{c.status}</dd>
              <dt>You are</dt><dd>{c.relationship}</dd>
            </dl>
            <div className={c.consent_at ? "consent given" : "consent"}>
              <strong>Use of your child's information</strong>
              <p>
                The school keeps your child's details, attendance, schoolwork, results and fee records in
                this system. Only you, any other linked parent, and the staff who need them can see them.
              </p>
              {c.consent_at ? (
                <>
                  <p>You agreed on {formatDate(c.consent_at)}.</p>
                  <button className="link danger" onClick={() => void setConsent(c, false)}>Withdraw consent</button>
                </>
              ) : (
                <button className="primary" onClick={() => void setConsent(c, true)}>I agree</button>
              )}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}
