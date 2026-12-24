import { useState } from "react";
import { api, saveFile } from "./api";
import { Modal } from "./Modal";
import PasswordInput from "./PasswordInput";
import { plural, useApi } from "./useApi";

type State = { is_on: boolean; codes_left: number };
type Setup = { qr: { size: number; path: string }; address: string; secret: string };
type Step = "password" | "scan" | "codes" | "off" | "new-codes";

// A phone can't scan its own screen, so there it gets a button instead of the QR code.
const onPhone = window.matchMedia("(pointer: coarse) and (max-width: 900px)").matches;

export default function TwoStep({ onClose }: { onClose: () => void }) {
  const state = useApi<State>("/me/two-step/");
  const [step, setStep] = useState<Step | null>(null);
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [setup, setSetup] = useState<Setup | null>(null);
  const [codes, setCodes] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);
  const [showQr, setShowQr] = useState(!onPhone);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  function go(next: Step | null) {
    setPassword("");
    setCode("");
    setError("");
    setStep(next);
  }

  function showCodes(found: { codes: string[] }) {
    setCodes(found.codes);
    setSaved(false);
    go("codes");
  }

  const submit = () =>
    run(async () => {
      if (step === "password") {
        setSetup(await api<Setup>("/me/two-step/start/", "POST", { password }));
        go("scan");
      } else if (step === "scan") {
        showCodes(await api("/me/two-step/confirm/", "POST", { code }));
      } else if (step === "new-codes") {
        showCodes(await api("/me/two-step/codes/", "POST", { password, code }));
      } else {
        await api("/me/two-step/off/", "POST", { password, code });
        await state.reload();
        go(null);
      }
    });

  const codeBox = (
    <label>
      Code from the app
      <input autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} maxLength={20} value={code} onChange={(e) => setCode(e.target.value)} required />
    </label>
  );
  const buttons = (label: string) => (
    <div className="actions">
      <button type="button" className="secondary" onClick={onClose}>Cancel</button>
      <button className="primary" disabled={busy}>{busy ? "Checking..." : label}</button>
    </div>
  );
  const problem = (error || state.error) && <p className="error" role="alert">{error || state.error}</p>;

  if (step === "codes") {
    return (
      <Modal title="Save your recovery codes" onClose={() => undefined}>
        <p>2-step verification is on. If you ever lose your phone, one of these codes lets you in. Each one works once.</p>
        <ul className="recovery">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
        <p className="warning">They are shown only now. Write them on paper, or keep them somewhere other than this phone.</p>
        <div className="actions">
          <button className="secondary" onClick={() => { saveFile(new Blob([codes.join("\n")], { type: "text/plain" }), "Recovery codes.txt"); setSaved(true); }}>Download</button>
          <button className="primary" onClick={() => { if (saved || window.confirm("Have you written the codes down? You can't see them again.")) onClose(); }}>I have saved them</button>
        </div>
      </Modal>
    );
  }

  if (step) {
    return (
      <Modal title={{ password: "Turn on 2-step verification", scan: "Add this account to your app", off: "Turn off 2-step verification", "new-codes": "New recovery codes" }[step]} onClose={onClose}>
        <form className="password-form" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
          {step === "scan" && setup ? (
            <>
              {onPhone && (
                <>
                  <p>On this phone, tap the button. Your authenticator app opens and adds the account.</p>
                  <a className="primary button-link" href={setup.address}>Open my authenticator app</a>
                  {!showQr && <button type="button" className="link" onClick={() => setShowQr(true)}>Use another phone or type a key</button>}
                </>
              )}
              {showQr && (
                <>
                  <p>In Google Authenticator, tap <strong>+</strong>, then <strong>Scan a QR code</strong>.</p>
                  <svg className="qr" viewBox={`-2 -2 ${setup.qr.size + 4} ${setup.qr.size + 4}`} role="img" aria-label="QR code for your authenticator app" shapeRendering="crispEdges">
                    <path d={setup.qr.path} fill="#000" />
                  </svg>
                  <p className="muted">Can't scan? Choose <strong>Enter a setup key</strong> in the app and type:</p>
                  <p className="secret">{setup.secret.match(/.{1,4}/g)?.join(" ")}</p>
                </>
              )}
              <p>Then type the 6 numbers the app shows.</p>
              {codeBox}
            </>
          ) : (
            <>
              {step === "password" && <p>First install Google Authenticator from your phone's app store. Then type your password here, to show it is you.</p>}
              {step === "new-codes" && <p>Your old recovery codes stop working.</p>}
              <PasswordInput label="Your password" autoComplete="current-password" value={password} onChange={setPassword} />
              {step !== "password" && codeBox}
            </>
          )}
          {problem}
          {buttons(step === "off" ? "Turn off" : step === "scan" ? "Turn on" : "Continue")}
        </form>
      </Modal>
    );
  }

  return (
    <Modal title="2-step verification" onClose={onClose}>
      <p>After your password, you also type a code from an app on your phone. Someone who learns your password still can't get in.</p>
      {problem}
      {state.data?.is_on ? (
        <>
          <p><span className="badge green">On</span> {plural(state.data.codes_left, "recovery code")} left.</p>
          <div className="actions">
            <button className="link danger" onClick={() => go("off")}>Turn off</button>
            <button className="secondary" onClick={() => go("new-codes")}>New recovery codes</button>
            <button className="primary" onClick={onClose}>Close</button>
          </div>
        </>
      ) : (
        <div className="actions">
          <button className="secondary" onClick={onClose}>Not now</button>
          <button className="primary" disabled={!state.data} onClick={() => go("password")}>Turn on</button>
        </div>
      )}
    </Modal>
  );
}
