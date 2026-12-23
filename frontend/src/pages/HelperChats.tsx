import { Bubbles } from "../Chat";
import type { HelperChat } from "../types";
import { formatDate, plural, useApi } from "../useApi";
import Worries from "./Worries";

export function ChatList({ chats, showName = false }: { chats: HelperChat[]; showName?: boolean }) {
  if (chats.length === 0) return <p className="muted none">No questions yet.</p>;
  return (
    <ul className="child-homework">
      {chats.map((c) => (
        <li key={c.id}>
          <details>
            <summary>
              <span>
                <strong>{showName ? c.learner_name : c.title}</strong>{" "}
                <small>{showName && `${c.classroom_name} · ${c.title} · `}{c.subject} · {formatDate(c.last_at)}</small>
              </span>
              <span className="badge purple">{plural(c.questions.length, "question")}</span>
            </summary>
            <div className="chat"><Bubbles questions={c.questions} asker={c.learner_name} /></div>
          </details>
        </li>
      ))}
    </ul>
  );
}

// The teacher's page: what children asked about the homework this teacher sets or marks.
export default function HelperChats({ isClassTeacher }: { isClassTeacher: boolean }) {
  const chats = useApi<HelperChat[]>("/helper/chats/");
  return (
    <>
      {isClassTeacher && <Worries />}
      <section className="card">
        <div className="card-head"><h2>Homework questions</h2></div>
        <p className="muted">
          See where children get stuck. To switch the helper off for one assignment, edit it on the{" "}
          <a href="#assignments">Assignments</a> page.
        </p>
        {chats.error && <p className="error" role="alert">{chats.error}</p>}
        {chats.data && <ChatList chats={chats.data} showName />}
      </section>
    </>
  );
}
