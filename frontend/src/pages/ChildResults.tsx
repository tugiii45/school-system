import { PdfButton } from "../homework";
import { ResultTable } from "../ResultTable";
import type { ChildReports } from "../types";
import { useApi } from "../useApi";

// A parent's page: every term with published results, newest first.
export default function ChildResults() {
  const children = useApi<ChildReports[]>("/results/children/");

  return (
    <>
      {children.error && <p className="error" role="alert">{children.error}</p>}
      {children.data?.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      {children.data?.map((c) => (
        <section className="card" key={c.id}>
          <div className="card-head"><h2>{c.name}</h2></div>
          {c.reports.length === 0 && <p className="muted none">No results yet. They appear here when the school publishes them.</p>}
          {c.reports.map((r, i) => (
            <details key={r.term} open={i === 0} className="report-comment">
              <summary><strong>{r.term_name}</strong></summary>
              <div className="report-comment"><ResultTable exams={r.exams} result={r} /></div>
              {r.teacher_comment && <p className="answer"><strong>Class teacher:</strong> {r.teacher_comment}</p>}
              {r.head_comment && <p className="answer"><strong>Head teacher:</strong> {r.head_comment}</p>}
              <div className="report-comment"><PdfButton path={`/results/report/${c.id}/${r.term}/`} label="Open report card (PDF)" /></div>
            </details>
          ))}
        </section>
      ))}
    </>
  );
}
