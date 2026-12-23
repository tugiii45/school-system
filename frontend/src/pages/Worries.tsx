import { useState } from "react";
import { api } from "../api";
import type { Worry } from "../types";
import { formatDate, formatTime, useApi } from "../useApi";

// Messages that need an adult. Only the administrator and the class teacher get these.
export default function Worries() {
  const worries = useApi<Worry[]>("/helper/worries/");
  const [error, setError] = useState("");

  async function followUp(worry: Worry) {
    if (!window.confirm(`Mark this as followed up? Do this only after someone has talked with ${worry.learner_name}.`)) return;
    setError("");
    try {
      await api(`/helper/worries/${worry.id}/follow-up/`, "POST");
      await worries.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  return (
    <section className="card">
      <div className="card-head"><h2>Children who may need help</h2></div>
      <p className="muted">
        The helper noticed worrying words here. It can be a false alarm, and it can also miss things. Follow your school's
        child protection steps. Parents don't see these messages, because one may be about someone at home.
        The child helpline is 116 (free).
      </p>
      {(error || worries.error) && <p className="error" role="alert">{error || worries.error}</p>}
      {worries.data?.length === 0 && <p className="muted none">Nothing to follow up.</p>}
      <ul className="worries">
        {worries.data?.map((w) => (
          <li key={w.id} className={w.followed_up_at ? "done" : ""}>
            <div>
              <strong>{w.learner_name}</strong> <small className="muted">{w.classroom_name} · {formatTime(w.asked_at)}</small>
              <p className="notice-body">{w.question}</p>
              {w.followed_up_at && <small className="text-green">Followed up by {w.followed_up_by || "someone who has left"}, {formatDate(w.followed_up_at)}</small>}
            </div>
            {!w.followed_up_at && (
              <button className="secondary" onClick={() => void followUp(w)}>Followed up<span className="hidden">: {w.learner_name}</span></button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
