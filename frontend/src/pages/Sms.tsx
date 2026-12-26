import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { FormModal } from "../Modal";
import type { SmsMessage, SmsSettings } from "../types";
import { formatTime, useApi } from "../useApi";

const kinds = [
  { id: "absence", label: "Absences", help: "When a child is marked absent today" },
  { id: "payment", label: "Payments", help: "When a payment is received, with the balance" },
  { id: "reminder", label: "Fee reminders", help: "Only when the bursar sends them" },
  { id: "reset", label: "Password codes", help: "When someone forgets their password" },
] as const;

const colours = { waiting: "amber", sending: "amber", practice: "purple", sent: "green", failed: "red" };

function modeText(s: SmsSettings) {
  if (s.mode === "practice") return "Practice mode. Messages are saved here, but no real SMS is sent.";
  if (s.mode === "sandbox") {
    return `Sandbox. Messages go to the pretend phone on the Africa's Talking website${s.test_number && ` (${s.test_number})`}. No real phone gets one.`;
  }
  if (s.mode === "test") return `Test mode. Every real SMS goes to ${s.test_number}, and never to a parent. At most ${s.test_limit} a day.`;
  if (s.mode === "live") return "Live. Messages go to real parents.";
  return "Nothing can be sent yet. Put a correct SMS_TEST_NUMBER in backend/.env, then restart Django.";
}

export default function Sms() {
  const settings = useApi<SmsSettings>("/sms/settings/");
  const [search, setSearch] = useState("");
  const [asked, setAsked] = useState("");
  const [failedOnly, setFailedOnly] = useState(false);
  const messages = useApi<SmsMessage[]>(`/sms/messages/?search=${encodeURIComponent(asked)}${failedOnly ? "&status=failed" : ""}`);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);

  // Ask Django when the typing stops, not after every letter.
  useEffect(() => {
    const timer = setTimeout(() => setAsked(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);

  // Look again while something is still on its way.
  const { data, reload: reloadList } = messages;
  const { reload: reloadSettings } = settings;
  const reload = useCallback(async () => { await Promise.all([reloadList(), reloadSettings()]); }, [reloadList, reloadSettings]);
  const moving = data?.some((m) => m.status === "waiting" || m.status === "sending");
  useEffect(() => {
    if (!moving) return;
    const timer = setInterval(() => void reload(), 3000);
    return () => clearInterval(timer);
  }, [moving, reload]);

  async function retry(message: SmsMessage) {
    setBusy(message.id);
    setError("");
    try {
      await api(`/sms/messages/${message.id}/retry/`, "POST");
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send it.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <section className="card">
        <div className="card-head">
          <h2>SMS settings</h2>
          <button className="primary" disabled={!settings.data} onClick={() => setEditing(true)}>Edit</button>
        </div>
        {settings.error && <p className="error" role="alert">{settings.error}</p>}
        {settings.data && (
          <>
            <p className={settings.data.mode === "blocked" ? "error" : "warning"}>{modeText(settings.data)}</p>
            <dl className="sms-settings">
              {kinds.map((k) => (
                <div key={k.id} className="pair"><dt>{k.label}</dt><dd>{settings.data?.[k.id] ? "On" : "Off"} <small className="muted">{k.help}</small></dd></div>
              ))}
              <div className="pair"><dt>Real SMS this month</dt><dd>{settings.data.sent_this_month} <small className="muted">Long messages count as 2 or more</small></dd></div>
            </dl>
          </>
        )}
      </section>

      <section className="card">
        <div className="card-head"><h2>Messages</h2><button className="link" onClick={() => void reload()}>Refresh</button></div>
        <div className="filters">
          <input type="search" aria-label="Search messages" placeholder="Name, phone or words" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select aria-label="Which messages" value={failedOnly ? "failed" : "all"} onChange={(e) => setFailedOnly(e.target.value === "failed")}>
            <option value="all">All messages</option>
            <option value="failed">Not sent only</option>
          </select>
        </div>
        {(error || messages.error) && <p className="error" role="alert">{error || messages.error}</p>}
        <ul className="sms-list">
          {data?.map((m) => (
            <li key={m.id}>
              <div className="sms-top">
                <strong>{m.person_name || m.learner_name || "Nobody"}</strong>
                <span className="muted">{m.phone || "No number"}</span>
                <span className={`badge ${colours[m.status]}`}>{m.status_name}</span>
                <small className="muted">{m.kind_name}, {formatTime(m.created_at)}</small>
                {m.can_retry && <button className="link" disabled={busy !== null} onClick={() => void retry(m)} aria-label={`Try again: ${m.person_name}`}>{busy === m.id ? "Sending..." : "Try again"}</button>}
              </div>
              <p className="wrap">{m.text}</p>
              {m.problem && <p className="text-red">{m.problem}</p>}
              {m.sent_to && m.sent_to !== m.phone && <small className="muted">{m.status === "practice" ? "Sandbox" : "Test mode"}: went to {m.sent_to}</small>}
            </li>
          ))}
        </ul>
        {data && data.length === 0 && <p className="muted none">{asked || failedOnly ? "No message found." : "No messages yet. Mark a child absent today to see one."}</p>}
        {data && data.length >= 200 && <p className="muted none">These are the newest 200. Search to find older ones.</p>}
      </section>

      {editing && settings.data && (
        <FormModal
          title="SMS settings"
          onClose={() => setEditing(false)}
          onSave={async (values) => {
            await api("/sms/settings/", "PATCH", Object.fromEntries(kinds.map((k) => [k.id, values[k.id] === "yes"])));
            await settings.reload();
          }}
        >
          {kinds.map((k) => (
            <label key={k.id}>{k.label}
              <select name={k.id} defaultValue={settings.data?.[k.id] ? "yes" : "no"}>
                <option value="yes">On</option>
                <option value="no">Off</option>
              </select>
              <small className="muted">{k.help}</small>
            </label>
          ))}
        </FormModal>
      )}
    </>
  );
}
