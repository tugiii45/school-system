import type { User } from "./api";
import { formatDate, useApi } from "./useApi";
import Calendar from "./Calendar";
import Donut from "./Donut";
import Icon from "./Icon";
import type { Cell, Tone } from "./sampleData";
import type { Notice, Summary } from "./types";
import { levelTones } from "./levels";
import { pagesFor } from "./menus";
import { dashboards } from "./sampleData";

const tones: Tone[] = ["blue", "green", "purple", "amber", "red"];

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}

// Marks a figure that is still made up.
function SampleTag() {
  return <span className="sample-tag">Sample</span>;
}

function BooksPicture() {
  return (
    <svg className="books" viewBox="0 0 260 120" aria-hidden="true">
      <ellipse cx="140" cy="112" rx="112" ry="6" fill="#c3dafd" />
      <path d="M52 82h32l-4 30H56z" fill="#fff" />
      <path d="M68 82C66 60 52 54 44 52c0 16 8 28 24 30zM68 82c0-26 14-34 24-36 0 20-8 32-24 36zM68 80c-4-24 0-38 4-46 8 14 6 32-4 46z" fill="#4caf6a" />
      <g>
        <rect x="104" y="88" width="126" height="22" rx="5" fill="#1d5fd6" />
        <rect x="116" y="92" width="114" height="14" fill="#fff" />
        <rect x="114" y="64" width="112" height="22" rx="5" fill="#f5a623" />
        <rect x="114" y="68" width="100" height="14" fill="#fff" />
        <rect x="108" y="40" width="112" height="22" rx="5" fill="#2f7bf0" />
        <rect x="120" y="44" width="100" height="14" fill="#fff" />
      </g>
      <path d="M164 8l46 14-46 14-46-14z" fill="#123f94" />
      <path d="M142 29v9c12 7 32 7 44 0v-9l-22 7z" fill="#0e3277" />
      <path d="M210 22v16" stroke="#f5a623" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export default function Dashboard({ user }: { user: User }) {
  const data = dashboards[user.role];
  const summary = useApi<Summary>("/summary/");
  const notices = useApi<Notice[]>("/notices/");

  // The tables that have real data. Any other role still sees a sample.
  const realRows: Cell[][] | undefined =
    user.role === "admin"
      ? (summary.data?.admissions ?? []).map((a) => [
          a.name,
          a.classroom,
          { badge: a.status, tone: a.status === "Active" ? "green" : "amber" },
          a.admission_number,
          formatDate(a.admitted_on),
        ])
      : user.role === "teacher"
        ? (summary.data?.submissions ?? []).map((w) => [
            w.learner,
            w.title,
            w.subject,
            { badge: w.status, tone: w.status === "Marked" ? "blue" : w.status === "Late" ? "amber" : "green" },
            formatDate(w.submitted_at),
          ])
        : user.role === "parent"
          ? (summary.data?.results ?? []).map((r) => [
              r.child,
              r.subject,
              r.exam,
              `${r.percent}%`,
              r.level ? { badge: r.level.name, tone: levelTones[r.level.position] } : "–",
            ])
          : undefined;
  // Only the bursar's chart is still a sample.
  const slices = user.role === "bursar" ? data.chart.slices : (summary.data?.performance ?? []);
  const rows = realRows ?? data.table.rows;
  const stats = data.stats.filter((s) => !s.needsClass || user.is_class_teacher);
  const shortcuts = pagesFor(user).filter((p) => p.id !== "dashboard").slice(0, 6);

  return (
    <>
      <section className="banner">
        <div>
          <p>{greeting()},</p>
          <h2>{user.first_name || user.username}!</h2>
          <p className="muted">{summary.data?.term || "Here is what is happening at school."}</p>
        </div>
        <BooksPicture />
      </section>

      {summary.error && <p className="error" role="alert">{summary.error}</p>}

      {summary.data?.absences?.map((a) => (
        <p className="alert" role="alert" key={a.id}>
          <Icon name="alert" />
          <span>
            <strong>{a.name}</strong> was marked absent on {formatDate(a.date)}.{a.note && ` Note: ${a.note}.`}{" "}
            <a href="#attendance">See attendance</a>
          </span>
        </p>
      ))}

      {summary.data?.badges?.map((b) => (
        <p className="alert good-news" key={b.id}>
          <Icon name="flame" />
          <span>
            <strong>{b.name} earned the "{b.badge} in a row" badge</strong> for handing in homework on time
            ({formatDate(b.date)}). A little praise goes a long way!
          </span>
        </p>
      ))}

      <section className="stats" aria-label="Summary">
        {stats.map((s) => {
          // Real figures come from Django: a plain number, or a value with its own note.
          const real = s.real && summary.data?.[s.real];
          const figure = typeof real === "object" ? real : { value: real ?? "–", note: s.note };
          return (
            <div className="card stat" key={s.label}>
              <span className={`tile ${s.tone}`}><Icon name={s.icon} size={24} /></span>
              <div>
                <span className="stat-label">{s.label}</span>
                <strong>{s.real ? figure.value : s.value}</strong>
                <small className={`text-${s.tone}`}>{s.real ? figure.note : s.note}</small>
              </div>
              {!s.real && <SampleTag />}
            </div>
          );
        })}
      </section>

      <div className="row two">
        <section className="card">
          <div className="card-head">
            <h2>{data.table.title} {!realRows && <SampleTag />}</h2>
            <a href={`#${data.table.page}`}>View all</a>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>{data.table.columns.map((c) => <th key={c}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((row, r) => (
                  <tr key={r}>
                    {row.map((cell, c) => (
                      <td key={c}>
                        {typeof cell === "string" ? cell : <span className={`badge ${cell.tone}`}>{cell.badge}</span>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {summary.data && realRows?.length === 0 && <p className="muted none">Nothing here yet.</p>}
          </div>
        </section>

        <section className="card">
          <div className="card-head">
            <h2>Notice Board</h2>
            <a href="#notices">View all</a>
          </div>
          <ul className="notices">
            {notices.data?.slice(0, 3).map((n) => (
              <li key={n.id}>
                <span className="tile blue"><Icon name="megaphone" /></span>
                <div>
                  <strong>{n.title}</strong>
                  <p className="clamp">{n.body}</p>
                  <small className="text-blue">{formatDate(n.created_at)}</small>
                </div>
              </li>
            ))}
            {notices.data?.length === 0 && <li className="muted">No notices yet.</li>}
          </ul>
        </section>
      </div>

      <div className="row three">
        <Calendar />
        <section className="card">
          <div className="card-head"><h2>Quick Access</h2></div>
          <div className="shortcuts">
            {shortcuts.map((p, i) => (
              <a key={p.id} href={`#${p.id}`}>
                <span className={`tile ${tones[i % tones.length]}`}><Icon name={p.icon} size={24} /></span>
                {p.label}
              </a>
            ))}
          </div>
        </section>
        <section className="card">
          <div className="card-head">
            <h2>{data.chart.title} {user.role === "bursar" && <SampleTag />}</h2>
            <a href={`#${data.chart.page}`}>View details</a>
          </div>
          {slices.length > 0
            ? <Donut chart={{ ...data.chart, slices }} />
            : <p className="muted none">No results yet.</p>}
        </section>
      </div>
    </>
  );
}
