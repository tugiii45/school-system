import { useState } from "react";
import { PdfButton } from "../homework";
import type { TimetableOverview, Week as WeekData } from "../types";
import { useApi } from "../useApi";
import Week from "../Week";
import ClassWeek from "./ClassWeek";
import LessonTimes from "./LessonTimes";

type Tab = "classes" | "teachers" | "times";
const tabs: { id: Tab; label: string }[] = [
  { id: "classes", label: "Classes" }, { id: "teachers", label: "Teachers" }, { id: "times", label: "Lesson times" },
];

// The administrator makes the timetable here.
export default function Timetable() {
  const overview = useApi<TimetableOverview>("/timetable/");
  const [tab, setTab] = useState<Tab>("classes");
  const [openClass, setOpenClass] = useState<number | null>(null);
  const [openTeacher, setOpenTeacher] = useState<number | null>(null);
  const [unsaved, setUnsaved] = useState(false);
  const data = overview.data;

  function mayLeave() {
    if (unsaved && !window.confirm("This timetable is not saved. Leave without saving?")) return false;
    setUnsaved(false);
    return true;
  }

  function show(next: Tab) {
    if (!mayLeave()) return;
    setTab(next);
    setOpenClass(null);
    setOpenTeacher(null);
    void overview.reload();
  }

  if (openClass !== null && data) {
    return (
      <ClassWeek
        key={openClass}
        id={openClass}
        classes={data.classes}
        onUnsaved={setUnsaved}
        onBack={() => { if (mayLeave()) { setOpenClass(null); void overview.reload(); } }}
        onOpen={(id) => { if (mayLeave()) { setOpenClass(id); void overview.reload(); } }}
      />
    );
  }
  const teacher = data?.teachers.find((t) => t.id === openTeacher);

  return (
    <>
      <div className="tabs" role="tablist">
        {tabs.map((t) => <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => show(t.id)}>{t.label}</button>)}
      </div>
      {overview.error && <p className="error" role="alert">{overview.error}</p>}
      {tab === "times" && <LessonTimes />}

      {tab !== "times" && data?.places === 0 && (
        <section className="card empty">
          <h2>First set the lesson times</h2>
          <p className="muted">Say when each lesson and break starts and ends. Then fill in each class.</p>
          <button className="primary" onClick={() => show("times")}>Set the lesson times</button>
        </section>
      )}

      {tab === "classes" && data !== null && data.places > 0 && (
        <>
          {data.clashes.length > 0 && (
            <section className="card">
              <h2 className="list-title">{data.clashes.length === 1 ? "1 teacher is" : `${data.clashes.length} times a teacher is`} in two classes at once</h2>
              <ul className="plain">
                {data.clashes.map((c, i) => <li key={i}><strong>{c.teacher}</strong>, {c.day}, {c.period}: {c.classes.join(" and ")}</li>)}
              </ul>
              <p className="muted report-comment">This is fine if the classes are taught together. Otherwise move one of them.</p>
            </section>
          )}
          {data.no_teacher.length > 0 && (
            <p className="warning">Nobody teaches these yet: {data.no_teacher.join("; ")}. Choose teachers on the <a href="#classes">Classes</a> page.</p>
          )}
          <section className="card">
            <div className="card-head">
              <h2>Class timetables</h2>
              {data.classes.some((c) => c.lessons > 0) && <PdfButton path="/timetable/pdf/" label="Print all (PDF)" />}
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Class</th><th>Lessons filled in</th><th><span className="hidden">Actions</span></th></tr></thead>
                <tbody>
                  {data.classes.map((c) => (
                    <tr key={c.id}>
                      <td>{c.name}</td>
                      <td><span className={`badge ${c.lessons === 0 ? "red" : c.lessons < data.places ? "amber" : "green"}`}>{c.lessons} of {data.places}</span></td>
                      <td className="row-actions"><button className="link" onClick={() => setOpenClass(c.id)} aria-label={`Open ${c.name}`}>Open</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {data.classes.length === 0 && <p className="muted none">First add classes on the Classes page.</p>}
          </section>
        </>
      )}

      {tab === "teachers" && data !== null && data.places > 0 && (teacher
        ? <TeacherWeek id={teacher.id} name={teacher.name} onBack={() => setOpenTeacher(null)} />
        : (
          <section className="card">
            <div className="card-head"><h2>Lessons a week</h2></div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Teacher</th><th className="number">Lessons</th><th><span className="hidden">Actions</span></th></tr></thead>
                <tbody>
                  {data.teachers.map((t) => (
                    <tr key={t.id}>
                      <td>{t.name}</td><td className="number">{t.lessons}</td>
                      <td className="row-actions"><button className="link" onClick={() => setOpenTeacher(t.id)} aria-label={`Open ${t.name}`}>Open</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}
    </>
  );
}

function TeacherWeek({ id, name, onBack }: { id: number; name: string; onBack: () => void }) {
  const { data, error } = useApi<WeekData>(`/timetable/teachers/${id}/`);
  return (
    <section className="card">
      <button className="link back" onClick={onBack}>← Back to the list</button>
      <div className="card-head"><h2>{name}</h2><PdfButton path={`/timetable/teachers/${id}/pdf/`} label="Print (PDF)" /></div>
      {error && <p className="error" role="alert">{error}</p>}
      {data && <Week week={data} empty="No lessons yet." />}
    </section>
  );
}
