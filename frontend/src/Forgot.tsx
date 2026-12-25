import { useState } from "react";
import { askForCode, resetPassword } from "./api";
import { advice } from "./ChangePassword";
import PasswordInput from "./PasswordInput";

type Props = { username: string; practice: boolean; onBack: () => void; onDone: (username: string) => void };

// "Forgot your password?" on the login page: ask for a code by SMS, then choose a new password.
export default function Forgot({ username: typed, practice, onBack, onDone }: Props) {
  const [username, setUsername] = useState(typed);
  const [asked, setAsked] = useState(false);
  const [code, setCode] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function send() {
    await askForCode(username);
    setCode("");
    setAsked(true);
  }

  return (
    <form
      className="login-form"
      onSubmit={(e) => {
        e.preventDefault();
        void run(asked ? async () => onDone(await resetPassword(username, code, next)) : send);
      }}
    >
      {asked ? (
        <>
          <div>
            <h1>Choose a new password</h1>
            <p className="muted">If this account can use SMS, a code is on its way to the phone number the school has. It works for 10 minutes.</p>
          </div>
          {practice && <p className="warning">Practice mode: no SMS is sent. The code is in the window where Django runs.</p>}
          <label>
            Code from the SMS
            <input autoComplete="one-time-code" inputMode="numeric" maxLength={20} value={code} onChange={(e) => setCode(e.target.value)} required autoFocus />
          </label>
          <input className="hidden" type="text" autoComplete="username" value={username} readOnly tabIndex={-1} aria-hidden="true" />
          <PasswordInput label="New password" autoComplete="new-password" value={next} onChange={setNext} />
          <p className="muted">{advice}</p>
        </>
      ) : (
        <>
          <div>
            <h1>Forgot your password?</h1>
            <p className="muted">We can send a code by SMS to the phone number the school has for you.</p>
          </div>
          <label>
            Username
            <input autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={150} value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus />
            <small className="muted">For parents this is usually your phone number.</small>
          </label>
        </>
      )}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" type="submit" disabled={busy}>
        {busy ? "Please wait..." : asked ? "Save new password" : "Send me a code"}
      </button>
      <button type="button" className="link" onClick={onBack}>Back to log in</button>
      {asked && (
        <div className="login-help muted">
          <p><strong>No SMS after a few minutes?</strong> <button type="button" className="link" disabled={busy} onClick={() => void run(send)}>Send a new code</button> or ask the school office.</p>
          <p>Administrators and bursars get a code only with 2-step verification on.</p>
        </div>
      )}
    </form>
  );
}
