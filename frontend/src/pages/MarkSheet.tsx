import { useState } from "react";
import { api } from "../api";
import { levelOf, levelTones } from "../levels";
import type { Level, SheetData } from "../types";
import { formatDate, useApi } from "../useApi";

type Entry = { score: string; absent: boolean };
type Props = { exam: string; classroom: string; subject: string; onUnsaved: (unsaved: boolean) => void };

export default function MarkSheet({ exam, classroom, subject, onUnsaved }: Props) {
  const sheet = useApi<SheetData>(`/results/sheet/?exam=${exam}&classroom=${classroom}&subject=${subject}`);
  const levels = useApi<Level[]>("/results/levels/");
  // Only what was changed. Everything else comes from Django.
  const [changes, setChanges] = useState<Record<number, Entry>>({});
  const [outOfText, setOutOfText] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  if (sheet.error) return <p className="error" role="alert">{sheet.error}</p>;
  if (!sheet.data) return <p className="muted none">Loading...</p>;
  const { learners, can_edit, saved_by, saved_at } = sheet.data;
  if (learners.length === 0) return <p className="muted none">This class has no learners yet.</p>;

  const outOf = outOfText === null ? sheet.data.out_of : Number(outOfText);
  const rows = learners.map((l) => {
    const entry = changes[l.id] ?? { score: l.score === null ? "" : String(l.score), absent: l.absent };
    const score = entry.score === "" ? null : Number(entry.score);
    const wrong = !entry.absent && score !== null && !(score >= 0 && score <= outOf);
    return { ...l, ...entry, number: score, wrong };
  });
  const empty = rows.filter((r) => !r.absent && r.number === null).length;
  const badTotal = !(Number.isInteger(outOf) && outOf >= 1 && outOf <= 1000);
  const hasChanges = outOfText !== null || Object.keys(changes).length > 0;

  function touched() {
    setSaved(false);
    onUnsaved(true);
  }

  async function save() {
    setBusy(true);
    setError("");
    try {
      await api("/results/sheet/", "POST", {
        exam, classroom, subject,
        out_of: outOf,
        marks: rows.map((r) => ({ learner: r.id, score: r.absent ? null : r.number, absent: r.absent })),
      });
      await sheet.reload();
      setChanges({});
      setOutOfText(null);
      setSaved(true);
      onUnsaved(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {!can_edit && <p className="warning report-comment">This exam is published, so its marks are locked. The administrator can unpublish it to make a correction.</p>}
      <label className="out-of">
        Marks out of
        <input
          className={badTotal ? "score wrong" : "score"}
          type="number" min={1} max={1000} step={1}
          value={outOfText ?? sheet.data.out_of}
          disabled={!can_edit || busy}
          onChange={(e) => { setOutOfText(e.target.value); touched(); }}
        />
      </label>
      <div className="table-wrap">
        <table className="sheet">
          <thead><tr><th>Learner</th><th>Marks</th><th>Absent</th><th>Percent</th><th>Level</th></tr></thead>
          <tbody>
            {rows.map((r) => {
              const percent = !r.absent && r.number !== null && !r.wrong && !badTotal ? (100 * r.number) / outOf : null;
              const level = percent === null ? undefined : levelOf(percent, levels.data ?? []);
              return (
                <tr key={r.id}>
                  <td>{r.name}<small>{r.admission_number}</small></td>
                  <td>
                    <input
                      className={r.wrong ? "score wrong" : "score"}
                      type="number" min={0} max={outOf} step={0.5} inputMode="decimal"
                      aria-label={`Marks for ${r.name}`}
                      aria-invalid={r.wrong}
                      value={r.absent ? "" : r.score}
                      disabled={!can_edit || busy || r.absent}
                      onChange={(e) => { setChanges({ ...changes, [r.id]: { score: e.target.value, absent: false } }); touched(); }}
                      onKeyDown={(e) => {
                        // Enter goes down to the next learner, like in a spreadsheet.
                        if (e.key !== "Enter") return;
                        const boxes = [...(e.currentTarget.closest("table")?.querySelectorAll<HTMLInputElement>("tbody .score:not(:disabled)") ?? [])];
                        boxes[boxes.indexOf(e.currentTarget) + 1]?.focus();
                      }}
                    />
                  </td>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`${r.name} was absent`}
                      checked={r.absent}
                      disabled={!can_edit || busy}
                      onChange={(e) => { setChanges({ ...changes, [r.id]: { score: "", absent: e.target.checked } }); touched(); }}
                    />
                  </td>
                  <td>{percent === null ? "–" : `${Math.floor(percent + 0.5)}%`}</td>
                  <td>{level ? <span className={`badge ${levelTones[level.position]}`}>{level.name}</span> : "–"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {can_edit && (
        <div className="save-bar">
          <span role="status">
            {saved && !hasChanges ? "Marks saved. " : ""}
            {empty > 0 ? `${empty} still empty` : "All marks are in"}
            {!hasChanges && !saved && saved_at && `. Last saved by ${saved_by || "a removed account"} on ${formatDate(saved_at)}`}
          </span>
          <button className="primary" disabled={busy || !hasChanges || badTotal || rows.some((r) => r.wrong)} onClick={() => void save()}>
            {busy ? "Saving..." : "Save marks"}
          </button>
        </div>
      )}
    </>
  );
}
