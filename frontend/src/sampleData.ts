// What each role's dashboard shows: the titles, icons and colours.
// The figures themselves come from Django (see SummaryView in school/views.py).
import type { Role } from "./api";
import type { IconName } from "./Icon";
import type { Summary } from "./types";

export type Tone = "blue" | "green" | "purple" | "amber" | "red";
export type Stat = { label: string; note?: string; icon: IconName; tone: Tone; real: Exclude<keyof Summary, "term" | "performance" | "results" | "admissions" | "submissions" | "absences" | "badges" | "payments">; needsClass?: boolean };
// One cell of a table: plain text, or a coloured badge.
export type Cell = string | { badge: string; tone: Tone };
export type Slice = { label: string; percent: number };

export type DashboardData = {
  stats: Stat[];
  table: { title: string; page: string; columns: string[] };
  // Slices run from best to worst. The first "goodSlices" add up to the middle number.
  chart: { title: string; page: string; caption: string; goodSlices: number };
};

export const dashboards: Record<Role, DashboardData> = {
  parent: {
    stats: [
      { label: "Average Score", icon: "chart", tone: "blue", real: "average" },
      { label: "Homework Streak", icon: "flame", tone: "amber", real: "streak" },
      { label: "Assignments Due", icon: "clipboard", tone: "purple", real: "due" },
      { label: "Attendance", icon: "check", tone: "green", real: "attendance" },
      { label: "Fee Balance", icon: "wallet", tone: "red", real: "fee_balance" },
    ],
    table: {
      title: "Recent Results",
      page: "results",
      columns: ["Child", "Subject", "Exam", "Score", "Level"],
    },
    chart: { title: "Performance Overview", page: "results", caption: "Meeting or above", goodSlices: 2 },
  },
  teacher: {
    stats: [
      { label: "Learners", note: "In my class", icon: "users", tone: "blue", real: "learners", needsClass: true },
      { label: "Present Today", icon: "check", tone: "green", real: "attendance", needsClass: true },
      { label: "To Mark", icon: "clipboard", tone: "purple", real: "to_mark" },
      { label: "On a Streak", icon: "flame", tone: "amber", real: "streak", needsClass: true },
      { label: "Need Support", icon: "alert", tone: "red", real: "need_support", needsClass: true },
    ],
    table: {
      title: "Recent Submissions",
      page: "assignments",
      columns: ["Learner", "Assignment", "Subject", "Status", "Date"],
    },
    chart: { title: "Class Performance", page: "results", caption: "Meeting or above", goodSlices: 2 },
  },
  admin: {
    stats: [
      { label: "Learners", note: "Enrolled", icon: "users", tone: "blue", real: "learners" },
      { label: "Staff", note: "Active accounts", icon: "user", tone: "purple", real: "staff" },
      { label: "Attendance", icon: "check", tone: "green", real: "attendance" },
      { label: "Fees Collected", icon: "wallet", tone: "amber", real: "fees_collected" },
      { label: "Classes", note: "In the school", icon: "book", tone: "red", real: "classes" },
    ],
    table: {
      title: "Recent Admissions",
      page: "learners",
      columns: ["Learner", "Grade", "Status", "Adm. No.", "Date"],
    },
    chart: { title: "School Performance", page: "results", caption: "Meeting or above", goodSlices: 2 },
  },
  bursar: {
    stats: [
      { label: "Collected", icon: "wallet", tone: "green", real: "collected" },
      { label: "Outstanding", icon: "alert", tone: "red", real: "outstanding" },
      { label: "Payments", icon: "receipt", tone: "blue", real: "payments_today" },
      { label: "Unmatched", icon: "search", tone: "amber", real: "unmatched" },
      { label: "In Arrears", icon: "users", tone: "purple", real: "in_arrears" },
    ],
    table: {
      title: "Recent Payments",
      page: "payments",
      columns: ["Learner", "Method", "Status", "Amount", "Date"],
    },
    chart: {
      title: "Fee Status",
      page: "arrears",
      caption: "Paid in full",
      goodSlices: 1,
    },
  },
};
