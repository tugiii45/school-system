import type { HelperQuestion } from "./types";
import { formatTime } from "./useApi";

// Questions and answers as speech bubbles. "asker" is You, or the child's name for adults.
export function Bubbles({ questions, asker }: { questions: HelperQuestion[]; asker: string }) {
  return questions.map((q) => (
    <div className="talk" key={q.id}>
      <p className="bubble mine"><small>{asker} · {formatTime(q.asked_at)}</small>{q.question}</p>
      <p className="bubble"><small>AI helper</small>{q.answer}</p>
    </div>
  ));
}
