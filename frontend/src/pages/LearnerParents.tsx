import { useState } from "react";
import { api } from "../api";
import { Modal } from "../Modal";
import type { Account, Learner } from "../types";
import { formatDate, useApi } from "../useApi";

type Props = { learner: Learner; onChange: () => Promise<void>; onClose: () => void };

// Links parents to a learner. A parent can only see a child they are linked to.
export default function LearnerParents({ learner, onChange, onClose }: Props) {
  const users = useApi<Account[]>("/users/");
  const [parent, setParent] = useState("");
  const [relationship, setRelationship] = useState("mother");
  const [error, setError] = useState("");

  const linked = learner.guardianships.map((g) => g.parent);
  const choices = (users.data ?? []).filter((u) => u.role === "parent" && u.is_active && !linked.includes(u.id));

  async function run(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
      setParent("");
      await onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  return (
    <Modal title={`Parents of ${learner.full_name}`} onClose={onClose}>
      <ul className="links">
        {learner.guardianships.map((g) => (
          <li key={g.id}>
            <div>
              <strong>{g.parent_name}</strong> <span className="muted">({g.relationship})</span>
              <p className="muted">
                {g.phone || "No phone"} · {g.consent_at ? `Consent given ${formatDate(g.consent_at)}` : "Waiting for consent"}
              </p>
            </div>
            <button
              className="link danger"
              onClick={() => {
                if (window.confirm(`Remove ${g.parent_name}? They will no longer see ${learner.full_name}.`)) {
                  void run(() => api(`/guardianships/${g.id}/`, "DELETE"));
                }
              }}
            >
              Remove
            </button>
          </li>
        ))}
        {learner.guardianships.length === 0 && <li className="muted">No parent linked yet.</li>}
      </ul>
      <form
        className="link-form"
        onSubmit={(e) => {
          e.preventDefault();
          void run(() => api("/guardianships/", "POST", { learner: learner.id, parent, relationship }));
        }}
      >
        <select aria-label="Parent" value={parent} onChange={(e) => setParent(e.target.value)} required>
          <option value="">Choose a parent</option>
          {choices.map((u) => <option key={u.id} value={u.id}>{u.first_name} {u.last_name} ({u.username})</option>)}
        </select>
        <select aria-label="Relationship" value={relationship} onChange={(e) => setRelationship(e.target.value)}>
          <option value="mother">Mother</option>
          <option value="father">Father</option>
          <option value="guardian">Guardian</option>
        </select>
        <button className="primary" type="submit">Link</button>
      </form>
      <p className="muted">Parent not listed? First create their account on the Staff &amp; Parents page.</p>
      {(error || users.error) && <p className="error" role="alert">{error || users.error}</p>}
      <div className="actions"><button className="secondary" onClick={onClose}>Close</button></div>
    </Modal>
  );
}
