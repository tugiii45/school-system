import { levelTones } from "./levels";
import type { Exam, LevelResult, Result } from "./types";

export function LevelBadge({ level }: { level: LevelResult | null }) {
  if (!level) return <>–</>;
  return <span className={`badge ${levelTones[level.position]}`}>{level.name}</span>;
}

const percent = (value: number | null) => (value === null ? "–" : `${value}%`);

// One learner's results for a term, as on the report card.
export function ResultTable({ exams, result }: { exams: Exam[]; result: Result }) {
  const several = exams.length > 1; // with one exam, an average would only repeat it
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Subject</th>
            {exams.map((e) => <th key={e.id}>{e.name}</th>)}
            {several && <th>Average</th>}
            <th>Level</th>
          </tr>
        </thead>
        <tbody>
          {result.rows.map((r) => (
            <tr key={r.subject}>
              <td>{r.subject}</td>
              {exams.map((e) => (
                <td key={e.id}>{!(e.id in r.scores) ? "–" : r.scores[e.id] === null ? "Absent" : `${r.scores[e.id]}%`}</td>
              ))}
              {several && <td><strong>{percent(r.average)}</strong></td>}
              <td><LevelBadge level={r.level} /></td>
            </tr>
          ))}
          <tr className="total">
            <td>Overall average</td>
            {several && exams.map((e) => <td key={e.id} />)}
            <td>{percent(result.average)}</td>
            <td><LevelBadge level={result.level} /></td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}
