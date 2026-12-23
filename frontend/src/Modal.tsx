import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";

type ModalProps = { title: string; onClose: () => void; children: ReactNode };

export function Modal({ title, onClose, children }: ModalProps) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const box = dialog.current;
    box?.showModal();
    return () => box?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <h2>{title}</h2>
      {children}
    </dialog>
  );
}

type FormModalProps = ModalProps & {
  onSave: (values: Record<string, string>, form: FormData) => Promise<unknown>;
};

// A pop-up form. Every input with a "name" is collected and given to onSave.
// Forms with a file use "form" instead, because it holds the file itself.
// If Django refuses the data, the reason is shown and the form stays open.
export function FormModal({ title, onClose, onSave, children }: FormModalProps) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <Modal title={title} onClose={onClose}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const values: Record<string, string> = {};
          const form = new FormData(e.currentTarget);
          form.forEach((value, name) => {
            if (typeof value === "string") values[name] = value.trim();
          });
          setBusy(true);
          setError("");
          try {
            await onSave(values, form);
            onClose();
          } catch (err) {
            setError(err instanceof Error ? err.message : "Could not save.");
            setBusy(false);
          }
        }}
      >
        <div className="fields">{children}</div>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="actions">
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="primary" disabled={busy}>{busy ? "Saving..." : "Save"}</button>
        </div>
      </form>
    </Modal>
  );
}
