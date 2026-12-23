import { useState } from "react";
import { api } from "../api";
import { homeworkStatus, Marks, PdfButton } from "../homework";
import { Celebration } from "../Streak";
import type { Homework, Streak } from "../types";
import { formatDate } from "../useApi";
import Helper from "./Helper";
import { makePdf } from "./scan";
import Scanner from "./Scanner";
import type { Page } from "./Scanner";

const MAX_BYTES = 10 * 1024 * 1024; // the same limit as in Django

type Props = {
  homework: Homework;
  streak: Streak | null;
  name: string;
  onUnsaved: (unsaved: boolean) => void;
  onBack: () => void;
  onSaved: () => Promise<void>;
};

// One assignment: read it, type or scan the answer, hand it in, see the marks.
export default function Work({ homework: h, streak, name, onUnsaved, onBack, onSaved }: Props) {
  const old = h.submission;
  const [writing, setWriting] = useState(!old);
  const [text, setText] = useState(old?.text ?? "");
  const [pages, setPages] = useState<Page[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [removeOld, setRemoveOld] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [busy, setBusy] = useState(false);
  // The streak before handing in, so we can see whether it grew.
  const [before, setBefore] = useState<Streak | null>(null);
  const [error, setError] = useState("");

  const status = homeworkStatus(h);
  const keepsOld = Boolean(old?.has_pdf) && !removeOld;
  const hasWork = text.trim() !== "" || pages.length > 0 || file !== null || keepsOld;

  async function handIn() {
    setError("");
    const pdf = pages.length ? makePdf(pages) : file;
    if (pdf && pdf.size > MAX_BYTES) {
      setError("The file is bigger than 10 MB. Remove a page and try again.");
      return;
    }
    const form = new FormData();
    form.set("text", text.trim());
    if (pdf) form.set("pdf", pdf, "work.pdf");
    else if (removeOld) form.set("remove_pdf", "true");
    setBusy(true);
    setBefore(streak);
    try {
      await api(`/student/assignments/${h.id}/submit/`, "POST", form);
      await onSaved();
      onUnsaved(false);
      setPages([]);
      setFile(null);
      setRemoveOld(false);
      setWriting(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not hand in your work.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button className="link back" onClick={onBack}>← All homework</button>
      <section className="card">
        <div className="card-head">
          <div>
            <small className="muted">{h.subject}</small>
            <h2 className="work-title">{h.title}</h2>
          </div>
          <span className={`badge ${status.tone}`}>{status.label}</span>
        </div>
        <p className="muted">Due {formatDate(h.due_date)}{h.max_marks !== null && ` · ${h.max_marks} marks`}</p>
        {h.instructions && <p className="notice-body instructions">{h.instructions}</p>}
        {h.has_pdf && (
          <div className="question-pdf"><PdfButton path={`/student/assignments/${h.id}/pdf/`} label="Open the questions (PDF)" /></div>
        )}
      </section>

      <Helper homework={h} />

      {!writing && before && streak && <Celebration before={before} now={streak} name={name} homework={h} />}

      {!writing && old && (
        <section className="card">
          <div className="card-head"><h2>Your work</h2></div>
          <p className="muted">Handed in on {formatDate(old.submitted_at)}{old.is_late && ", after the due date"}.</p>
          {old.text && <p className="notice-body answer">{old.text}</p>}
          {old.has_pdf && <PdfButton path={`/student/submissions/${old.id}/pdf/`} />}
          <Marks submission={old} max={h.max_marks} />
          {old.can_replace && (
            <div className="actions"><button className="secondary" onClick={() => setWriting(true)}>Change my work</button></div>
          )}
        </section>
      )}

      {writing && (
        <section className="card work-form">
          <h2>Your answer</h2>
          <p className="muted">Type your answer, scan your written pages, or do both.</p>
          {h.is_past_due && (
            <p className="warning">The due date has passed. You can still hand this in once, and it will be marked as late.</p>
          )}
          <label>
            Type here
            <textarea
              rows={7}
              maxLength={20000}
              value={text}
              onChange={(e) => {
                setText(e.target.value);
                onUnsaved(true);
              }}
            />
          </label>

          <h3>Written pages</h3>
          {keepsOld && !pages.length && !file && (
            <p>
              You already handed in scanned pages. They stay unless you add new ones.{" "}
              <button className="link danger" onClick={() => { setRemoveOld(true); onUnsaved(true); }}>Remove them</button>
            </p>
          )}
          {!file && (
            <Scanner
              pages={pages}
              onBusy={setScanning}
              onChange={(next) => {
                setPages(next);
                onUnsaved(true);
              }}
            />
          )}
          {!pages.length && (
            file ? (
              <p>{file.name} <button className="link danger" onClick={() => setFile(null)}>Remove</button></p>
            ) : (
              <label className="link pdf-pick">
                I already have a PDF
                <input
                  type="file"
                  accept="application/pdf"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] ?? null);
                    onUnsaved(true);
                  }}
                />
              </label>
            )
          )}

          {error && <p className="error" role="alert">{error}</p>}
          <div className="actions">
            {old && <button className="secondary" onClick={onBack}>Cancel</button>}
            <button className="primary" disabled={busy || scanning || !hasWork} onClick={() => void handIn()}>
              {busy ? "Handing in..." : "Hand in"}
            </button>
          </div>
        </section>
      )}
    </>
  );
}
