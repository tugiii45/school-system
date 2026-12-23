import { useEffect, useRef, useState } from "react";
import { OfflineError, RefusedError } from "../api";
import type { User } from "../api";
import { dropWaiting, keepWaiting, sendRegister, useOffline } from "../offline";
import { statuses } from "../statuses";
import type { AttendanceStatus, RegisterData } from "../types";
import { formatDate, useApi } from "../useApi";

type Mark = { status: AttendanceStatus | ""; note: string };
type Props = {
  user: User;
  classId: number;
  className: string;
  date: string;
  onUnsaved: (unsaved: boolean) => void;
  onSaved: () => Promise<void>;
};

const labelOf = (status: string) => statuses.find((s) => s.id === status)?.label ?? "Not marked";

// The same rule as in Django: a teacher can correct the last 7 days.
function isRecent(date: string) {
  const weekAgo = new Date();
  weekAgo.setDate(weekAgo.getDate() - 7);
  return date >= weekAgo.toLocaleDateString("en-CA");
}

export default function Register({ user, classId, className, date, onUnsaved, onSaved }: Props) {
  const register = useApi<RegisterData>(`/attendance/register/?classroom=${classId}&date=${date}`);
  const device = useOffline(user.id);
  // Only what the teacher has changed. The rest comes from the waiting copy or from Django.
  const [changes, setChanges] = useState<Record<number, Mark>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  const waiting = device.waiting.find((w) => w.classroom === classId && w.date === date);
  const list = device.classes.find((c) => c.id === classId);
  const canWaitOffline = user.role === "teacher";
  const offline = canWaitOffline && register.offline;

  // When the waiting copy has been sent, load what Django has now.
  const { reload } = register;
  const wasWaiting = useRef(Boolean(waiting));
  useEffect(() => {
    if (wasWaiting.current && !waiting) void reload();
    wasWaiting.current = Boolean(waiting);
  }, [waiting, reload]);

  if (register.error && !offline) return <p className="error" role="alert">{register.error}</p>;
  if (!register.data && !offline) return <p className="muted none">Loading...</p>;
  const learners: (Mark & { id: number; name: string; admission_number: string })[] =
    register.data?.learners ?? list?.learners.map((l) => ({ ...l, status: "" as const, note: "" })) ?? [];
  if (learners.length === 0) {
    return <p className="muted none">{offline ? "This class list is not on this device yet." : "This class has no learners yet."}</p>;
  }

  const canEdit = register.data?.can_edit ?? isRecent(date);
  const waitingMarks = Object.fromEntries(waiting?.marks.map((m) => [m.learner, m]) ?? []);
  const marks = learners.map((l) => ({
    ...l,
    ...(waitingMarks[l.id] && { status: waitingMarks[l.id].status, note: waitingMarks[l.id].note }),
    ...changes[l.id],
  }));
  const left = marks.filter((m) => !m.status).length;
  const hasChanges = Object.keys(changes).length > 0;
  const conflict = waiting?.problem === "conflict" && register.data?.saved_at;
  const different = conflict
    ? marks.flatMap((m) => {
        const theirs = register.data?.learners.find((l) => l.id === m.id);
        return theirs && (theirs.status !== m.status || theirs.note !== m.note) ? [{ mine: m, theirs }] : [];
      })
    : [];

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
    const item = {
      classroom: classId,
      className,
      date,
      marks: marks.map((m) => ({ learner: m.id, status: m.status as AttendanceStatus, note: m.note.trim() })),
      // What the teacher could see when choosing these marks.
      base: register.data ? register.data.saved_at : (waiting?.base ?? null),
      markedAt: new Date().toISOString(),
    };
    try {
      try {
        await sendRegister(item);
        dropWaiting(user.id, item);
        setSaved(true);
      } catch (err) {
        const refused = err instanceof RefusedError ? err.status : 0;
        if (refused === 409 && !canWaitOffline) {
          await reload(); // shows what the other person saved, next to these marks
          throw new Error(`${err instanceof Error ? err.message : ""} Check the marks, then save again to replace theirs.`);
        }
        if (!canWaitOffline || !(err instanceof OfflineError || refused === 409 || refused === 401)) throw err;
        keepWaiting(user.id, refused === 409 ? { ...item, problem: "conflict" } : item);
        if (refused === 401) {
          setChanges({});
          onUnsaved(false);
          throw new Error("Your login has ended, but your marks are safe on this device. Refresh the page and log in to send them.");
        }
      }
      await reload();
      setChanges({});
      onUnsaved(false);
      await onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  function keepTheirs() {
    dropWaiting(user.id, { classroom: classId, date });
    setChanges({});
    onUnsaved(false);
  }

  const savedAt = register.data?.saved_at;
  const status = left > 0
    ? `${left} still to mark`
    : hasChanges
      ? "Ready to save"
      : waiting
        ? "Saved on this device"
        : saved
          ? "Register saved."
          : "Everyone is marked";

  return (
    <>
      <p className="muted">
        {offline
          ? "No internet. You can still mark the class, but this page can't show whether someone already has."
          : savedAt
            ? `Last saved by ${register.data?.saved_by || "a removed account"} on ${new Date(savedAt).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}.`
            : "Not marked yet for this day."}
      </p>
      {!canEdit && <p className="warning">This day is more than a week ago. Ask the administrator to correct it.</p>}
      {waiting && !waiting.problem && <p className="warning">Your marks are saved on this device and will be sent when there is internet.</p>}
      {waiting?.problem === "refused" && <p className="error" role="alert">This register could not be sent: {waiting.message} Check the marks and save again.</p>}

      {conflict && (
        <div className="compare" role="alert">
          <strong>{register.data?.saved_by || "Someone"} has also marked this class for {formatDate(date)}. Which one is right?</strong>
          <ul>
            {different.map(({ mine, theirs }) => (
              <li key={mine.id}>
                <strong>{mine.name}</strong>: yours says {labelOf(mine.status)}{mine.note && ` (${mine.note})`}, theirs says {labelOf(theirs.status)}{theirs.note && ` (${theirs.note})`}
              </li>
            ))}
            {different.length === 0 && <li>Both are now the same.</li>}
          </ul>
          <div className="buttons">
            <button className="primary" disabled={busy || left > 0} onClick={() => void save()}>Use mine</button>
            <button className="secondary" disabled={busy} onClick={keepTheirs}>Use theirs</button>
          </div>
        </div>
      )}

      <ul className="register">
        {marks.map((m) => (
          <li key={m.id}>
            <div>
              <strong>{m.name}</strong>
              <small>{m.admission_number}</small>
            </div>
            <fieldset className="choices" disabled={!canEdit || busy} aria-label={m.name}>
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
                disabled={!canEdit || busy}
                onChange={(e) => change({ [m.id]: { status: m.status, note: e.target.value } })}
              />
            )}
          </li>
        ))}
      </ul>

      {error && <p className="error" role="alert">{error}</p>}
      {canEdit && !conflict && (
        <div className="save-bar">
          <span role="status">{status}</span>
          <div className="row-actions">
            {left > 0 && <button className="secondary" onClick={markRestPresent}>Mark the rest present</button>}
            <button className="primary" disabled={busy || left > 0 || !(hasChanges || waiting?.problem)} onClick={() => void save()}>
              {busy ? "Saving..." : "Save register"}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
