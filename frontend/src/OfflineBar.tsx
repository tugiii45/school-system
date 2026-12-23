import { useEffect, useState } from "react";
import type { User } from "./api";
import { prepare, sendWaiting, useOffline } from "./offline";
import { formatDate, plural } from "./useApi";

// The strip under the top bar. It also does the work in the background: saving the
// class lists, and sending waiting registers when the internet is back.
export default function OfflineBar({ user }: { user: User }) {
  const { waiting } = useOffline(user.id);
  const [online, setOnline] = useState(navigator.onLine);
  const [sent, setSent] = useState(0);
  const marksAttendance = user.is_class_teacher;
  const toSend = waiting.filter((w) => !w.problem).length;

  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  useEffect(() => {
    if (marksAttendance && online) prepare(user.id).catch(() => undefined); // next time, then
  }, [marksAttendance, online, user.id]);

  // Try at once, then every 20 seconds, and whenever the teacher comes back to the app.
  useEffect(() => {
    if (!toSend) return;
    const send = () => void sendWaiting(user.id).then((n) => { if (n) setSent(n); });
    send();
    const timer = setInterval(send, 20_000);
    window.addEventListener("online", send);
    document.addEventListener("visibilitychange", send);
    return () => {
      clearInterval(timer);
      window.removeEventListener("online", send);
      document.removeEventListener("visibilitychange", send);
    };
  }, [toSend, user.id]);

  useEffect(() => {
    if (!sent) return;
    const timer = setTimeout(() => setSent(0), 8000);
    return () => clearTimeout(timer);
  }, [sent]);

  const problem = waiting.find((w) => w.problem);
  if (problem) {
    return (
      <div className="offline-bar problem" role="alert">
        The {problem.className} register for {formatDate(problem.date)} needs you to look at it.
        <a href="#attendance">Open attendance</a>
      </div>
    );
  }
  if (toSend) {
    return (
      <div className="offline-bar" role="status">
        {plural(toSend, "register")} saved on this device, waiting for internet. Keep the app open to send.
      </div>
    );
  }
  if (sent) return <div className="offline-bar sent" role="status">{plural(sent, "register")} sent.</div>;
  if (!online) {
    return (
      <div className="offline-bar" role="status">
        No internet. {marksAttendance ? <>You can still <a href="#attendance">mark attendance</a>.</> : "Some pages won't open."}
      </div>
    );
  }
  return null;
}
