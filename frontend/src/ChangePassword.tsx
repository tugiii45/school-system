import { useState } from "react";
import { changePassword } from "./api";
import type { User } from "./api";
import { Modal } from "./Modal";
import PasswordInput from "./PasswordInput";

export const advice = "At least 8 letters or numbers, but not only numbers. Three words together are easy to remember, like a fruit, a colour and an animal.";

// Lets the phone or browser save the new password under the right name.
const HiddenUsername = ({ username }: { username: string }) => (
  <input className="hidden" type="text" autoComplete="username" value={username} readOnly tabIndex={-1} aria-hidden="true" />
);

// Opened from the menu.
export function ChangePassword({ username, onClose }: { username: string; onClose: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <Modal title="Password changed" onClose={onClose}>
        <p>Use the new one from now on. Your other phones and computers have been logged out.</p>
        <div className="actions"><button className="primary" onClick={onClose}>Close</button></div>
      </Modal>
    );
  }
  return (
    <Modal title="Change password" onClose={onClose}>
      <form
        className="password-form"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          try {
            await changePassword(next, current);
            setDone(true);
          } catch (err) {
            setError(err instanceof Error ? err.message : "Could not change the password.");
          } finally {
            setBusy(false);
          }
        }}
      >
        <HiddenUsername username={username} />
        <PasswordInput label="Password now" autoComplete="current-password" value={current} onChange={setCurrent} />
        <PasswordInput label="New password" autoComplete="new-password" value={next} onChange={setNext} />
        <p className="muted">{advice}</p>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="actions">
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy}>{busy ? "Saving..." : "Change password"}</button>
        </div>
      </form>
    </Modal>
  );
}

// Shown instead of the app after logging in with a password from the office.
export function FirstPassword({ user, onDone, onLogout }: { user: User; onDone: (user: User) => void; onLogout: () => void }) {
  const [next, setNext] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <div className="password-page">
      <form
        className="login-form"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          try {
            onDone(await changePassword(next));
          } catch (err) {
            setError(err instanceof Error ? err.message : "Could not save the password.");
            setBusy(false);
          }
        }}
      >
        <div>
          <h1>Choose your own password</h1>
          <p className="muted">Welcome, {user.first_name || user.username}. The school office knows the password you just used, so choose a new one that only you know.</p>
        </div>
        <HiddenUsername username={user.username} />
        <PasswordInput label="New password" autoComplete="new-password" value={next} onChange={setNext} />
        <p className="muted">{advice}</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Saving..." : "Save and continue"}</button>
        <button type="button" className="link" onClick={onLogout}>Log out</button>
      </form>
    </div>
  );
}
