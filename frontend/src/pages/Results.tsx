import { useState } from "react";
import type { User } from "../api";
import Exams from "./Exams";
import EnterMarks from "./EnterMarks";
import ReportCards from "./ReportCards";

type Tab = "marks" | "reports" | "exams";

// Marks, report cards and exams for staff. Each person gets only the tabs they can use.
export default function Results({ user }: { user: User }) {
  const isAdmin = user.role === "admin";
  const [tab, setTab] = useState<Tab>(isAdmin ? "exams" : "marks");
  const [unsaved, setUnsaved] = useState(false);

  const tabs: { id: Tab; label: string }[] = [
    ...(isAdmin ? [{ id: "exams" as const, label: "Exams" }] : []),
    { id: "marks", label: "Enter marks" },
    ...(isAdmin || user.is_class_teacher ? [{ id: "reports" as const, label: "Report cards" }] : []),
  ];

  // Returns false when the person decides to stay and save first.
  function mayLeave() {
    if (unsaved && !window.confirm("You have marks that are not saved. Leave without saving?")) return false;
    setUnsaved(false);
    return true;
  }

  return (
    <>
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => { if (tab !== t.id && mayLeave()) setTab(t.id); }}>
            {t.label}
          </button>
        ))}
      </div>
      {tab === "exams" && <Exams />}
      {tab === "marks" && <EnterMarks mayLeave={mayLeave} onUnsaved={setUnsaved} />}
      {tab === "reports" && <ReportCards isAdmin={isAdmin} />}
    </>
  );
}
