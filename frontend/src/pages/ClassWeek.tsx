import { useState } from "react";
import { api, RefusedError } from "../api";
import { PdfButton } from "../homework";
import type { ClassTimetable, TimetableOverview } from "../types";
import { plural, useApi } from "../useApi";
import { days, Times } from "../Week";

type Props = {
  id: number;
  classes: TimetableOverview["classes"];
  onUnsaved: (unsaved: boolean) => void;
  onBack: () => void;
  onOpen: (id: number) => void;
};

// What a box holds: "s12" is subject 12, "tGames" is the title Games, "" is empty.
type Boxes = Record<string, string>;
const others = ["Assembly", "Games", "Library", "Clubs", "Life Skills", "Private Study"];

const toBoxes = (lessons: ClassTimetable["lessons"]): Boxes =>
  Object.fromEntries(lessons.map((l) => [`${l.day}-${l.period}`, l.subject ? `s${l.subject}` : `t${l.title}`]));

export default function ClassWeek({ id, classes, onUnsaved, onBack, onOpen }: Props) {
  const saved = useApi<ClassTimetable>(`/timetable/classes/${id}/`);
  const [changed, setChanged] = useState<Boxes | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  const data = saved.data;
  if (!data) return saved.error ? <p className="error" role="alert">{saved.error}</p> : <p className="muted none">Loading...</p>;

  const boxes = changed ?? toBoxes(data.lessons);
  const subject = (box: string) => (box.startsWith("s") ? data.subjects.find((s) => `s${s.id}` === box) : undefined);
  const lessons = data.periods.filter((p) => !p.is_break);
  const filled = Object.entries(boxes).filter(([, box]) => box);
  const titles = [...new Set([...others, ...filled.filter(([, b]) => b.startsWith("t")).map(([, b]) => b.slice(1))])];
  const next = classes[classes.findIndex((c) => c.id === id) + 1];

  // Which class this teacher is with at that time, or nothing.
  const clash = (place: string) => {
    const teacher = subject(boxes[place] ?? "")?.teacher;
    return teacher ? data.busy[teacher]?.[place] : undefined;
  };
  const clashCount = filled.filter(([place]) => clash(place)).length;

  // How often each subject comes in the week.
  const counts = new Map<string, number>();
  for (const [, box] of filled) {
    const name = subject(box)?.name ?? box.slice(1);
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }

  function change(now: Boxes) {
    setChanged(now);
    setDone(false);
    onUnsaved(true);
  }

  function choose(place: string, value: string) {
    if (value !== "new") return change({ ...boxes, [place]: value });
    const title = window.prompt("What is it called?")?.trim().slice(0, 40);
    if (title) change({ ...boxes, [place]: `t${title}` });
  }

  async function copyFrom(other: number) {
    if (filled.length && !window.confirm("This replaces what is in the boxes now. Go on?")) return;
    setError("");
    try {
      change(toBoxes((await api<ClassTimetable>(`/timetable/classes/${other}/`)).lessons));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not copy.");
    }
  }

  async function save(allow_clashes: boolean) {
    setBusy(true);
    setError("");
    const body = {
      allow_clashes,
      lessons: filled.map(([place, box]) => {
        const [day, period] = place.split("-").map(Number);
        return { day, period, subject: box.startsWith("s") ? Number(box.slice(1)) : null, title: box.startsWith("t") ? box.slice(1) : "" };
      }),
    };
    try {
      await api(`/timetable/classes/${id}/`, "PUT", body);
      await saved.reload();
      setChanged(null);
      onUnsaved(false);
      setDone(true);
    } catch (err) {
      // Someone else booked the teacher a moment ago: load that, and keep these changes.
      if (err instanceof RefusedError && err.status === 409) {
        setChanged(boxes);
        await saved.reload();
      }
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  function trySave() {
    if (clashCount && !window.confirm(`${plural(clashCount, "lesson")} in red: the teacher is with another class at that time. Save anyway? Choose OK only if the classes are taught together.`)) return;
    void save(clashCount > 0);
  }

  return (
    <section className="card">
      <button className="link back" onClick={onBack}>← Back to all classes</button>
      <div className="card-head">
        <h2>{data.name}</h2>
        <div className="buttons">
          <select className="copy-from" aria-label="Copy from another class" value="" onChange={(e) => void copyFrom(Number(e.target.value))}>
            <option value="">Copy from...</option>
            {classes.filter((c) => c.id !== id && c.lessons > 0).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          {!changed && data.lessons.length > 0 && <PdfButton path={`/timetable/classes/${id}/pdf/`} label="Print (PDF)" />}
        </div>
      </div>
      <p className="muted">Choose what happens in each box. The teacher comes from the Classes page.</p>
      <div className="table-wrap report-comment">
        <table className="week edit">
          <thead><tr><th>Time</th>{days.map((d) => <th key={d.id}>{d.name}</th>)}</tr></thead>
          <tbody>
            {data.periods.map((p) => (
              <tr key={p.id} className={p.is_break ? "rest" : ""}>
                <th scope="row">{p.name}<Times period={p} /></th>
                {p.is_break ? <td colSpan={5} /> : days.map((d) => {
                  const place = `${d.id}-${p.id}`;
                  const box = boxes[place] ?? "";
                  const chosen = subject(box);
                  const other = clash(place);
                  return (
                    <td key={d.id} className={other ? "clash" : ""}>
                      <select aria-label={`${d.name}, ${p.name}`} value={box} disabled={busy} onChange={(e) => choose(place, e.target.value)}>
                        <option value="">–</option>
                        <optgroup label="Subjects">{data.subjects.map((s) => <option key={s.id} value={`s${s.id}`}>{s.name}</option>)}</optgroup>
                        <optgroup label="Other">{titles.map((t) => <option key={t} value={`t${t}`}>{t}</option>)}<option value="new">Something else...</option></optgroup>
                      </select>
                      {other
                        ? <small>{chosen?.teacher_name} is with {other}</small>
                        : chosen && <small className={chosen.teacher ? "muted" : "text-amber"}>{chosen.teacher_name || "No teacher yet"}</small>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {counts.size > 0 && (
        <p className="muted report-comment"><strong>In the week:</strong> {[...counts].sort((a, b) => b[1] - a[1]).map(([name, n]) => `${name} ${n}`).join(", ")}</p>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="save-bar">
        <span role="status">
          {filled.length} of {lessons.length * 5} filled{clashCount > 0 && <span className="text-red">, {clashCount} in red</span>}{changed ? "" : done ? ". Saved." : ""}
        </span>
        <div className="row-actions">
          {done && !changed && next && <button className="secondary" onClick={() => onOpen(next.id)}>Next: {next.name}</button>}
          <button className="primary" disabled={busy || !changed} onClick={trySave}>{busy ? "Saving..." : "Save timetable"}</button>
        </div>
      </div>
    </section>
  );
}
