import { useState } from "react";
import { login } from "./api";
import type { User } from "./api";
import Icon from "./Icon";
import { anyWaiting } from "./offline";

export default function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <div className="login">
      <div className="login-brand">
        <Icon name="cap" size={72} />
        <h1>School System</h1>
        <p>Attendance, assignments, results and fees in one place.</p>
      </div>
      <form
        className="card login-form"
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
        <h2>Log in</h2>
        <p className="muted">Use the account your school gave you.</p>
        {anyWaiting() && <p className="warning">Attendance is waiting on this device. Log in to send it.</p>}
        <label>
          Username
          <input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Logging in..." : "Log in"}
        </button>
      </form>
    </div>
  );
}
