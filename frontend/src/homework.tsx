// Pieces shared by the teacher, parent and student homework pages.
import { useState } from "react";
import { openPdf } from "./api";
import type { Homework, Submission } from "./types";
import type { Tone } from "./sampleData";

export function homeworkStatus({ submission, is_past_due, is_excused }: Homework): { label: string; tone: Tone } {
  if (submission?.marked_at) return { label: "Marked", tone: "blue" };
  if (submission) return submission.is_late ? { label: "Handed in late", tone: "amber" } : { label: "Handed in", tone: "green" };
  if (is_excused) return { label: "Excused", tone: "blue" };
  return is_past_due ? { label: "Overdue", tone: "red" } : { label: "To do", tone: "purple" };
}

export function PdfButton({ path, label = "Open scanned pages (PDF)" }: { path: string; label?: string }) {
  const [error, setError] = useState("");
  return (
    <>
      <button
        type="button"
        className="secondary"
        onClick={() => {
          setError("");
          openPdf(path).catch((err: Error) => setError(err.message));
        }}
      >
        {label}
      </button>
      {error && <p className="error" role="alert">{error}</p>}
    </>
  );
}

export function Marks({ submission, max }: { submission: Submission; max: number | null }) {
  if (!submission.marked_at) return null;
  return (
    <div className="marks">
      {submission.score !== null && <strong>{submission.score}{max !== null && ` / ${max}`}</strong>}
      {submission.feedback && <p className="notice-body">{submission.feedback}</p>}
    </div>
  );
}
