import { useState } from "react";
import { api } from "../api";
import { statuses } from "../statuses";
import type { AttendanceStatus, RegisterData } from "../types";
import { useApi } from "../useApi";

type Mark = { status: AttendanceStatus | ""; note: string };
type Props = {
  classId: number;
  date: string;
  onUnsaved: (unsaved: boolean) => void;
  onSaved: () => Promise<void>;
};

export default function Register({ classId, date, onUnsaved, onSaved }: Props) {
  const register = useApi<RegisterData>(`/attendance/register/?classroom=${classId}&date=${date}`);
  // Only what the teacher has changed. Everything else comes from Django.
  const [changes, setChanges] = useState<Record<number, Mark>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  if (register.error) return <p className="error" role="alert">{register.error}</p>;
  if (!register.data) return <p className="muted none">Loading...</p>;

  const { learners, can_edit, saved_by, saved_at } = register.data;
  if (learners.length === 0) return <p className="muted none">This class has no learners yet.</p>;

  const marks = learners.map((l) => ({ ...l, ...changes[l.id] }));
  const left = marks.filter((m) => !m.status).length;
  const hasChanges = Object.keys(changes).length > 0;

  function change(next: Record<number, Mark>) {
    setChanges({ ...changes, ...next });
    setSaved(false);
    onUnsaved(true);
  }

  // Fills only the empty ones, so marks already chosen are kept.
  function markRestPresent() {
    change(Object.fromEntries(
      marks.filter((m) => !m.status).map((m) => [m.id, { status: "present" as const, note: "" }]),
    ));
  }

  async function save() {
    setBusy(true);
    setError("");
    try {
      await api("/attendance/register/", "POST", {
        classroom: classId,
        date,
        marks: marks.map((m) => ({ learner: m.id, status: m.status, note: m.note.trim() })),
      });
      await register.reload();
      setChanges({});
      setSaved(true);
      onUnsaved(false);
      await onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <p className="muted">
        {saved_at
          ? `Last saved by ${saved_by || "a removed account"} on ${new Date(saved_at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}.`
          : "Not marked yet for this day."}
      </p>
      {!can_edit && <p className="warning">This day is more than a week ago. Ask the administrator to correct it.</p>}

      <ul className="register">
        {marks.map((m) => (
          <li key={m.id}>
            <div>
              <strong>{m.name}</strong>
              <small>{m.admission_number}</small>
            </div>
            <fieldset className="choices" disabled={!can_edit || busy} aria-label={m.name}>
              {statuses.map((s) => (
                <label key={s.id} className={m.status === s.id ? s.id : ""}>
                  <input
                    type="radio"
                    name={`status-${m.id}`}
                    checked={m.status === s.id}
                    onChange={() => change({ [m.id]: { status: s.id, note: m.note } })}
                  />
                  {s.label}
                </label>
              ))}
            </fieldset>
            {m.status && m.status !== "present" && (
              <input
                className="note"
                aria-label={`Note for ${m.name}`}
                placeholder="Note (parent can see it)"
                maxLength={200}
                value={m.note}
                disabled={!can_edit || busy}
                onChange={(e) => change({ [m.id]: { status: m.status, note: e.target.value } })}
              />
            )}
          </li>
        ))}
      </ul>

      {error && <p className="error" role="alert">{error}</p>}
      {can_edit && (
        <div className="save-bar">
          <span role="status">
            {left > 0 ? `${left} still to mark` : saved ? "Register saved." : hasChanges ? "Ready to save" : "Everyone is marked"}
          </span>
          <div className="row-actions">
            {left > 0 && <button className="secondary" onClick={markRestPresent}>Mark the rest present</button>}
            <button className="primary" disabled={busy || left > 0 || !hasChanges} onClick={() => void save()}>
              {busy ? "Saving..." : "Save register"}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
