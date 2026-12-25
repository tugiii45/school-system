import { useState } from "react";
import { homeworkStatus } from "../homework";
import SchoolLogo from "../SchoolLogo";
import { StreakCard } from "../Streak";
import type { Homework, Streak, Student, Week as WeekData } from "../types";
import { formatDate, useApi } from "../useApi";
import Week from "../Week";
import Work from "./Work";

// Everything a child sees. It has no menu to the parent's pages, and Django
// refuses the student token everywhere else.
export default function StudentApp({ onExit }: { onExit: () => void }) {
  const me = useApi<Student>("/student/me/");
  const homework = useApi<Homework[]>("/student/assignments/");
  const streak = useApi<Streak>("/student/streak/");
  const week = useApi<WeekData>("/student/timetable/");
  const [openId, setOpenId] = useState<number | null>(null);
  const [unsaved, setUnsaved] = useState(false);
  const open = homework.data?.find((h) => h.id === openId);

  function leave(action: () => void) {
    if (unsaved && !window.confirm("You have not handed in this work. Leave without handing it in?")) return;
    setUnsaved(false);
    action();
  }

  const waiting = (homework.data ?? []).filter((h) => !h.submission).reverse(); // soonest first
  const todo = waiting.filter((h) => !h.is_excused);
  const excused = waiting.filter((h) => h.is_excused);
  const done = (homework.data ?? []).filter((h) => h.submission);

  const list = (title: string, items: Homework[]) =>
    items.length > 0 && (
      <section>
        <h2 className="list-title">{title}</h2>
        <ul className="homework">
          {items.map((h) => {
            const status = homeworkStatus(h);
            return (
              <li key={h.id}>
                <button className="card" onClick={() => setOpenId(h.id)}>
                  <span>
                    <small>{h.subject}</small>
                    <strong>{h.title}</strong>
                    <small>Due {formatDate(h.due_date)}</small>
                  </span>
                  <span className={`badge ${status.tone}`}>
                    {h.submission?.marked_at && h.submission.score !== null
                      ? `${h.submission.score} / ${h.max_marks}`
                      : status.label}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </section>
    );

  return (
    <div className="content student">
      <header className="topbar">
        <SchoolLogo size={40} />
        <div className="student-name">
          <strong>{me.data?.full_name ?? "Student"}</strong>
          <small>{me.data?.classroom_name}</small>
        </div>
        <button className="secondary" onClick={() => leave(onExit)}>Finish</button>
      </header>
      <main>
        {(me.error || homework.error || streak.error) && (
          <section className="card empty">
            <p className="error" role="alert">{me.error || homework.error || streak.error}</p>
            <button className="primary" onClick={onExit}>Go to the login page</button>
          </section>
        )}
        {open ? (
          <Work
            key={open.id}
            homework={open}
            onUnsaved={setUnsaved}
            onBack={() => leave(() => setOpenId(null))}
            streak={streak.data}
            name={me.data?.first_name ?? ""}
            onSaved={async () => { await Promise.all([homework.reload(), streak.reload()]); }}
          />
        ) : (
          me.data && homework.data && (
            <>
              <section className="banner">
                <div>
                  <p>Hello,</p>
                  <h2>{me.data.first_name}!</h2>
                  <p className="muted">
                    {todo.length ? `You have ${todo.length} to hand in.` : "You have handed in everything. Well done!"}
                  </p>
                </div>
              </section>
              {streak.data && <StreakCard streak={streak.data} name={me.data.first_name} />}
              {list("To do", todo)}
              {list("Handed in", done)}
              {list("Excused", excused)}
              {week.data !== null && week.data.lessons.length > 0 && (
                <section className="card">
                  <div className="card-head"><h2>My timetable</h2></div>
                  <Week week={week.data} empty="" />
                </section>
              )}
            </>
          )
        )}
      </main>
    </div>
  );
}
