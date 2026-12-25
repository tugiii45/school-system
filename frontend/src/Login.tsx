import { useEffect, useState } from "react";
import { CodeNeededError, forgotInfo, login } from "./api";
import type { User } from "./api";
import Forgot from "./Forgot";
import { useSchoolName } from "./brand";
import { anyWaiting } from "./offline";
import PasswordInput from "./PasswordInput";
import SchoolLogo from "./SchoolLogo";
import schoolPhoto from "./assets/school.jpg";

export default function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const name = useSchoolName();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [codeStep, setCodeStep] = useState(false); // 2-step verification: now the code
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sms, setSms] = useState({ on: false, practice: false }); // can people get a code by SMS?
  const [forgot, setForgot] = useState(false);
  const [changed, setChanged] = useState(false);

  useEffect(() => {
    forgotInfo().then(setSms).catch(() => undefined); // no internet: the page then says to ask the office
  }, []);

  return (
    <div className="login">
      <div className="login-side">
        <img src={schoolPhoto} alt="" />
        <div className="login-brand">
          <SchoolLogo size={60} tile />
          <strong>{name}</strong>
        </div>
        <p>Attendance, homework, results and fees for the whole school, in one place.</p>
      </div>
      {forgot ? (
        <Forgot
          username={username}
          practice={sms.practice}
          onBack={() => setForgot(false)}
          onDone={(found) => { setUsername(found); setPassword(""); setError(""); setChanged(true); setForgot(false); }}
        />
      ) : <form
        className="login-form"
        onSubmit={async (e) => {
          e.preventDefault();
          setError("");
          setBusy(true);
          try {
            onLogin(await login(username, password, codeStep ? code : ""));
          } catch (err) {
            const first = err instanceof CodeNeededError && !codeStep;
            if (err instanceof CodeNeededError) {
              setCodeStep(true);
              setCode("");
            }
            setError(first ? "" : err instanceof Error ? err.message : "Login failed.");
            setBusy(false);
          }
        }}
      >
        {codeStep ? (
          <CodeStep code={code} onChange={setCode} />
        ) : (
          <>
            <div>
              <h1>Log in</h1>
              <p className="muted">Use the account your school gave you.</p>
            </div>
            {changed && <p className="alert good-news" role="status">Your password is changed. Log in with the new one.</p>}
            {anyWaiting() && <p className="warning">Attendance is waiting on this device. Log in to send it.</p>}
            <label>
              Username
              <input autoComplete="username" autoCapitalize="none" spellCheck={false} value={username} onChange={(e) => setUsername(e.target.value)} required />
            </label>
            <PasswordInput label="Password" autoComplete="current-password" value={password} onChange={setPassword} />
          </>
        )}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Logging in..." : codeStep ? "Continue" : "Log in"}
        </button>
        {codeStep ? (
          <button type="button" className="link" onClick={() => { setCodeStep(false); setPassword(""); setError(""); }}>Back</button>
        ) : (
          <div className="login-help muted">
            {sms.on
              ? <p><button type="button" className="link" onClick={() => { setForgot(true); setChanged(false); }}>Forgot your password?</button></p>
              : <p><strong>Forgot your password?</strong> Ask the school office for a new one.</p>}
            <p><strong>Learners:</strong> ask your parent to log in and open your page.</p>
          </div>
        )}
      </form>}
    </div>
  );
}

function CodeStep({ code, onChange }: { code: string; onChange: (code: string) => void }) {
  return (
    <>
      <div>
        <h1>Type your code</h1>
        <p className="muted">Open your authenticator app and type the 6 numbers it shows for this school.</p>
      </div>
      <label>
        Code
        <input autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} maxLength={20} value={code} onChange={(e) => onChange(e.target.value)} required autoFocus />
      </label>
      <p className="muted">Lost your phone? Type one of your recovery codes instead, or ask the school office.</p>
    </>
  );
}
