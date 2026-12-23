import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Bubbles } from "../Chat";
import Icon from "../Icon";
import type { HelperState, Homework } from "../types";
import { plural } from "../useApi";

// The homework helper inside one assignment. Django decides whether the child may
// use it, how many questions are left, and what is sent to the AI.
export default function Helper({ homework: h }: { homework: Homework }) {
  const path = `/student/assignments/${h.id}/helper/`;
  const [state, setState] = useState<HelperState | null>(null);
  const [text, setText] = useState("");
  const [asking, setAsking] = useState(""); // the question being answered now
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  const count = state?.questions.length ?? 0;
  useEffect(() => {
    if (asking || count) end.current?.scrollIntoView({ block: "nearest" });
  }, [asking, count]);

  async function open() {
    setBusy(true);
    setError("");
    try {
      setState(await api<HelperState>(path));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open the helper.");
    } finally {
      setBusy(false);
    }
  }

  async function ask() {
    const question = text.trim();
    if (!question || busy) return;
    setBusy(true);
    setError("");
    setAsking(question);
    setText("");
    try {
      setState(await api<HelperState>(path, "POST", { question }));
    } catch (err) {
      setText(question); // so the child doesn't have to type it again
      setError(err instanceof Error ? err.message : "Could not ask.");
    } finally {
      setAsking("");
      setBusy(false);
    }
  }

  if (!state) {
    return (
      <section className="card helper-closed">
        <span className="tile purple"><Icon name="spark" size={24} /></span>
        <div><strong>Stuck?</strong><p className="muted">The AI helper can give you a hint.</p></div>
        <button className="secondary" disabled={busy} onClick={() => void open()}>Ask for help</button>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
    );
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2>Homework helper</h2>
        <button className="link" onClick={() => setState(null)} disabled={busy}>Close</button>
      </div>
      <p className="muted">
        This is a computer program (AI), not a person. It gives hints, not answers, and it can be wrong.
        Your parents and teachers can read your homework questions. Don't type names, phone numbers or where you live.
      </p>
      {state.practice && <p className="warning">Practice mode: these are ready-made replies, not a real AI.</p>}
      {h.has_pdf && !state.blocked && <p className="muted">The helper can't see the PDF. Type the question you need help with.</p>}

      <div className="chat" role="log" aria-label="Chat with the homework helper">
        <Bubbles questions={state.questions} asker="You" />
        {asking && (
          <div className="talk">
            <p className="bubble mine"><small>You</small>{asking}</p>
            <p className="bubble waiting"><small>AI helper</small>Thinking... This can take a minute or two.</p>
          </div>
        )}
        {state.safe_reply && !asking && <p className="bubble safe">{state.safe_reply}</p>}
        <div ref={end} />
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {state.blocked ? (
        <p className="warning">{state.blocked}</p>
      ) : (
        <form
          className="ask"
          onSubmit={(e) => {
            e.preventDefault();
            void ask();
          }}
        >
          <textarea
            aria-label="Your question"
            placeholder="What do you need help with?"
            rows={2}
            maxLength={1000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button className="primary" disabled={busy || !text.trim()}>Ask</button>
          <small className="muted">{state.left ? `${plural(state.left, "question")} left today` : "No questions left today. Come back tomorrow."}</small>
        </form>
      )}
    </section>
  );
}
