// The homework streak, as the child and their parent see it.
import Icon from "./Icon";
import { cheer, homeNote } from "./student/messages";
import type { Homework, Streak } from "./types";
import { plural } from "./useApi";

const FREEZES = 2; // each term, the same as in Django

export function StreakLine({ streak: s }: { streak: Streak }) {
  return (
    <div className="streak-line">
      <span className={s.current ? "flame" : "flame out"}><Icon name="flame" /> {s.current} on time in a row</span>
      <span>Best: {s.best}</span>
      <span><Icon name="snowflake" size={16} /> {plural(s.freezes_left, "freeze")} left</span>
    </div>
  );
}

export function StreakCard({ streak: s, name }: { streak: Streak; name: string }) {
  const note = homeNote(s, name);
  // Badges come from the best streak, so the goal is to beat that.
  const goal = s.next_badge;
  return (
    <section className="card streak-card" aria-label="Homework streak">
      <div className="streak-top">
        <span className={s.current ? "flame" : "flame out"}><Icon name="flame" size={58} /></span>
        <div>
          <strong>{s.current}</strong>
          <span>on time in a row</span>
        </div>
        <div className="freezes">
          <div role="img" aria-label={`${plural(s.freezes_left, "freeze")} left`}>
            {Array.from({ length: FREEZES }, (_, i) => (
              <span key={i} className={i < s.freezes_left ? "" : "used"}><Icon name="snowflake" size={24} /></span>
            ))}
          </div>
          <small className="muted">{plural(s.freezes_left, "freeze")} left</small>
        </div>
      </div>
      {note && <p>{note}</p>}
      {goal && (
        <div>
          <div className="goal"><i style={{ width: `${(100 * s.current) / goal}%` }} /></div>
          <small className="muted">{goal - s.current} more in a row for your {goal} badge</small>
        </div>
      )}
      {s.badges.length > 0 && (
        <ul className="badges" aria-label="Your badges">
          {s.badges.map((b) => <li key={b}><Icon name="flame" size={16} /> {b} in a row</li>)}
        </ul>
      )}
    </section>
  );
}

type CelebrationProps = { before: Streak; now: Streak; name: string; homework: Homework };

// Shown right after handing in. The words are in student/messages.ts.
export function Celebration({ before, now, name, homework }: CelebrationProps) {
  const message = cheer(before, now, name, homework);
  if (!message) return null;
  return (
    <section className="card celebrate" role="status">
      <span className={now.current ? "flame" : "flame out"}><Icon name="flame" size={44} /></span>
      <div>
        <strong>{message.title}</strong>
        <p>{message.text}</p>
      </div>
    </section>
  );
}
