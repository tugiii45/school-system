import { PdfButton } from "../homework";
import type { ChildWeek, TeacherWeeks } from "../types";
import { useApi } from "../useApi";
import Week from "../Week";

// A teacher: their own lessons, then the class they look after.
export function TeacherTimetable() {
  const { data, error } = useApi<TeacherWeeks>("/timetable/mine/");
  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      {data && (
        <section className="card">
          <div className="card-head">
            <h2>My lessons</h2>
            {data.mine.lessons.length > 0 && <PdfButton path="/timetable/mine/pdf/" label="Print (PDF)" />}
          </div>
          <Week week={data.mine} empty="You have no lessons on the timetable yet." />
        </section>
      )}
      {data?.classes.map((c) => (
        <section className="card" key={c.id}>
          <div className="card-head">
            <h2>{c.name}, my class</h2>
            {c.week.lessons.length > 0 && <PdfButton path={`/timetable/classes/${c.id}/pdf/`} label="Print (PDF)" />}
          </div>
          <Week week={c.week} empty="The school has not made this timetable yet." />
        </section>
      ))}
    </>
  );
}

export function ChildTimetable() {
  const { data, error } = useApi<ChildWeek[]>("/timetable/children/");
  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      {data?.length === 0 && (
        <section className="card empty">
          <h2>No children linked yet</h2>
          <p className="muted">Ask the school office to link your child to your account.</p>
        </section>
      )}
      {data?.map((c) => (
        <section className="card" key={c.id}>
          <div className="card-head">
            <h2>{c.name}{c.classroom_name && `, ${c.classroom_name}`}</h2>
            {c.week !== null && c.week.lessons.length > 0 && <PdfButton path={`/timetable/classes/${c.classroom}/pdf/`} label="Print (PDF)" />}
          </div>
          {c.week ? <Week week={c.week} empty="The school has not made this timetable yet." /> : <p className="muted none">Not in a class yet.</p>}
        </section>
      ))}
    </>
  );
}
