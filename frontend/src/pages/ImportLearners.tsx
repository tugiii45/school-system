import { useState } from "react";
import { api, apiFetch, saveFile } from "../api";
import { Modal } from "../Modal";
import type { ImportResult } from "../types";
import { plural } from "../useApi";

type Props = { onSaved: () => Promise<void>; onClose: () => void };

function saveLogins(text: string) {
  const bytes = Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
  saveFile(new Blob([bytes]), "Parent logins.xlsx");
}

// Django reads the file and says what it would do. Only then can the office add everyone.
export default function ImportLearners({ onSaved, onClose }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [found, setFound] = useState<ImportResult | null>(null);
  const [done, setDone] = useState(false);
  const [downloaded, setDownloaded] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function run(label: string, action: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setBusy("");
    }
  }

  function send(chosen: File, save: boolean) {
    const form = new FormData();
    form.set("file", chosen);
    if (save) form.set("save", "yes");
    return api<ImportResult>("/learners/import/", "POST", form);
  }

  const getTemplate = () =>
    run("template", async () => {
      const res = await apiFetch("/learners/import/");
      if (!res.ok) throw new Error("Could not download the file.");
      saveFile(await res.blob(), "Learners.xlsx");
    });

  function choose(chosen: File | undefined) {
    if (!chosen) return;
    setFile(chosen);
    setFound(null);
    void run("check", async () => setFound(await send(chosen, false)));
  }

  function close() {
    if (busy === "save") return;
    if (done && found?.logins && !downloaded && !window.confirm("You have not downloaded the parent logins. The passwords can't be shown again. Close anyway?")) return;
    onClose();
  }

  if (done && found) {
    return (
      <Modal title="Learners added" onClose={close}>
        <p>{plural(found.learners, "learner")} added, with {plural(found.new_parents, "new parent login")}.</p>
        {found.logins && (
          <>
            <p className="warning">Download the parent logins now. The passwords can't be shown again.</p>
            <button className="primary" onClick={() => { saveLogins(found.logins ?? ""); setDownloaded(true); }}>Download parent logins (Excel)</button>
            <p className="muted">Give each parent only their own row. Delete the file when every parent has theirs.</p>
          </>
        )}
        <div className="actions"><button className="secondary" onClick={close}>Close</button></div>
      </Modal>
    );
  }

  return (
    <Modal title="Import learners from Excel" onClose={close}>
      <ol className="steps">
        <li>
          <p>Download the empty file and fill it in. The second sheet explains each column.</p>
          <button className="secondary" disabled={busy !== ""} onClick={() => void getTemplate()}>Download empty file</button>
        </li>
        <li>
          <label>
            Choose the filled-in file. Nothing is added yet.
            <input
              type="file"
              accept=".xlsx"
              disabled={busy !== ""}
              // Lets the same file be chosen again after correcting it.
              onClick={(e) => { e.currentTarget.value = ""; }}
              onChange={(e) => choose(e.target.files?.[0])}
            />
          </label>
        </li>
      </ol>
      {busy === "check" && <p className="muted" role="status">Checking {file?.name}...</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {found && found.problem_count > 0 && (
        <div role="alert">
          <p className="warning">{plural(found.problem_count, "problem")} to correct in Excel. Save the file, then choose it again.</p>
          <ul className="problems">
            {found.problems.map((p, i) => <li key={i}><strong>Row {p.row}</strong> {p.text}</li>)}
          </ul>
          {found.problem_count > found.problems.length && <p className="muted">Showing the first {found.problems.length}.</p>}
        </div>
      )}
      {found && found.problem_count === 0 && (
        <div role="status">
          <h3>Ready to add from {file?.name}</h3>
          <ul className="plain">
            <li>{plural(found.learners, "learner")}</li>
            <li>{plural(found.new_parents, "new parent login")}{found.known_parents > 0 && `, and ${plural(found.known_parents, "parent")} already here`}</li>
            {found.new_classes.length > 0 && <li>New classes: {found.new_classes.join(", ")}. If one is a typing mistake, correct it in Excel first.</li>}
            {found.without_email > 0 && <li>{plural(found.without_email, "new parent")} without an email. That is fine, they can still log in.</li>}
            {found.without_parent > 0 && <li>{plural(found.without_parent, "learner")} without a parent. You can add the parent later.</li>}
            {found.already_here > 0 && <li>{plural(found.already_here, "learner")} already in the system. They will be left as they are.</li>}
          </ul>
        </div>
      )}
      <div className="actions">
        <button className="secondary" disabled={busy === "save"} onClick={close}>Cancel</button>
        {file && found && found.problem_count === 0 && found.learners > 0 && (
          <button
            className="primary"
            disabled={busy !== ""}
            onClick={() => void run("save", async () => {
              setFound(await send(file, true));
              setDone(true);
              await onSaved();
            })}
          >
            {busy === "save" ? "Adding..." : `Add ${plural(found.learners, "learner")}`}
          </button>
        )}
      </div>
    </Modal>
  );
}
