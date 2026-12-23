import Icon from "../Icon";
import type { ClassListLearner, ClassStreak } from "../types";
import { plural, useApi } from "../useApi";

export default function MyClass() {
  const learners = useApi<ClassListLearner[]>("/learners/");
  const streaks = useApi<ClassStreak[]>("/streaks/class/");
  const classNames = [...new Set(learners.data?.map((l) => l.classroom_name))].join(", ");

  return (
    <section className="card">
      <div className="card-head">
        <h2>{classNames || "My class"}</h2>
        {learners.data && <span className="muted">{plural(learners.data.length, "learner")}</span>}
      </div>
      {(learners.error || streaks.error) && <p className="error" role="alert">{learners.error || streaks.error}</p>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Adm. No.</th><th>Name</th><th>Class</th><th>Gender</th><th>Homework streak</th><th>Parents</th></tr></thead>
          <tbody>
            {learners.data?.map((l) => {
              const streak = streaks.data?.find((s) => s.learner === l.id);
              return (
              <tr key={l.id}>
                <td>{l.admission_number}</td>
                <td>{l.full_name}</td>
                <td>{l.classroom_name}</td>
                <td>{l.gender === "F" ? "Female" : "Male"}</td>
                <td>
                  {streak && (
                    <span className={streak.current ? "flame" : "flame out"}>
                      <Icon name="flame" size={18} /> {streak.current} <small className="muted">best {streak.best}</small>
                    </span>
                  )}
                </td>
                <td>
                  {l.guardianships.map((g) => (
                    <div key={g.id}>{g.parent_name} {g.phone && <a href={`tel:${g.phone}`}>{g.phone}</a>}</div>
                  ))}
                  {l.guardianships.length === 0 && <span className="muted">None linked</span>}
                </td>
              </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {learners.data?.length === 0 && (
        <p className="muted none">No learners yet. The administrator chooses your class and adds learners to it.</p>
      )}
    </section>
  );
}
