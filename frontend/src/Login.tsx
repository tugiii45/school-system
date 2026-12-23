import { useState } from "react";
import { login, schoolName } from "./api";
import type { User } from "./api";
import Icon from "./Icon";
import { anyWaiting } from "./offline";
import schoolPhoto from "./assets/school.jpg";

export default function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showing, setShowing] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <div className="login">
      <div className="login-side">
        <img src={schoolPhoto} alt="" />
        <div className="login-brand">
          <Icon name="cap" size={44} />
          <strong>{schoolName()}</strong>
        </div>
        <p>Attendance, homework, results and fees for the whole school, in one place.</p>
      </div>
      <form
        className="login-form"
        onSubmit={async (e) => {
          e.preventDefault();
          setError("");
          setBusy(true);
          try {
            onLogin(await login(username, password));
          } catch (err) {
            setError(err instanceof Error ? err.message : "Login failed.");
            setBusy(false);
          }
        }}
      >
        <div>
          <h1>Log in</h1>
          <p className="muted">Use the account your school gave you.</p>
        </div>
        {anyWaiting() && <p className="warning">Attendance is waiting on this device. Log in to send it.</p>}
        <label>
          Username
          <input autoComplete="username" autoCapitalize="none" spellCheck={false} value={username} onChange={(e) => setUsername(e.target.value)} required />
        </label>
        <div className="password">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type={showing ? "text" : "password"}
            autoComplete="current-password"
            autoCapitalize="none"
            spellCheck={false}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button type="button" className="link" aria-pressed={showing} onClick={() => setShowing(!showing)}>
            {showing ? "Hide" : "Show"}<span className="hidden"> password</span>
          </button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Logging in..." : "Log in"}
        </button>
        <div className="login-help muted">
          <p><strong>Can't log in?</strong> Ask the school office to help you.</p>
          <p><strong>Learners:</strong> ask your parent to log in and open your page.</p>
        </div>
      </form>
    </div>
  );
}
