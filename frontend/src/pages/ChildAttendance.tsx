import { statuses } from "../statuses";
import type { ChildDays } from "../types";
import { formatDate, useApi } from "../useApi";

export default function ChildAttendance() {
  const children = useApi<ChildDays[]>("/attendance/children/");

  return (
    <>
      {children.error && <p className="error" role="alert">{children.error}</p>}
      {children.data?.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      <div className="children">
        {children.data?.map((c) => (
          <section className="card" key={c.id}>
            <div className="card-head">
              <h2>{c.name}</h2>
              <span className="muted">{c.period}{c.percent !== null && <>: <strong>{c.percent}%</strong></>}</span>
            </div>
            <div className="day-counts">
              {statuses.map((s) => <div key={s.id} className={s.tone}><b>{c.counts[s.id]}</b>{s.label}</div>)}
            </div>
            {c.days.length === 0 && <p className="muted none">No days marked yet.</p>}
            {c.days.length > 0 && (
              <table>
                <thead><tr><th>Day</th><th>Attendance</th></tr></thead>
                <tbody>
                  {c.days.map((d) => {
                    const status = statuses.find((s) => s.id === d.status);
                    return (
                      <tr key={d.date}>
                        <td>{formatDate(d.date)}</td>
                        <td className="wrap">
                          <span className={`badge ${status?.tone}`}>{status?.label}</span> {d.note}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </section>
        ))}
      </div>
    </>
  );
}
