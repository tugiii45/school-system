// SAMPLE DATA. The figures here are made up, and the dashboard tags them "Sample".
// A stat with "real" gets its number from Django instead (see SummaryView in school/views.py).
import type { Role } from "./api";
import type { IconName } from "./Icon";

export type Tone = "blue" | "green" | "purple" | "amber" | "red";
export type Stat = { label: string; value: string; note: string; icon: IconName; tone: Tone; real?: "learners" | "staff" | "classes" | "attendance" };
// One cell of a table: plain text, or a coloured badge.
export type Cell = string | { badge: string; tone: Tone };
export type Slice = { label: string; percent: number };

export type DashboardData = {
  stats: Stat[];
  table: { title: string; page: string; columns: string[]; rows: Cell[][] };
  // Slices run from best to worst. The first "goodSlices" add up to the middle number.
  chart: { title: string; page: string; caption: string; goodSlices: number; slices: Slice[] };
};

const cbcLevels = ["Exceeding", "Meeting", "Approaching", "Below"];
const levels = (percents: number[]): Slice[] =>
  percents.map((percent, i) => ({ label: cbcLevels[i], percent }));

export const dashboards: Record<Role, DashboardData> = {
  parent: {
    stats: [
      { label: "Average Score", value: "76%", note: "This term", icon: "chart", tone: "blue" },
      { label: "Homework Streak", value: "6", note: "On time in a row", icon: "flame", tone: "amber" },
      { label: "Assignments Due", value: "3", note: "This week", icon: "clipboard", tone: "purple" },
      { label: "Attendance", value: "", note: "", icon: "check", tone: "green", real: "attendance" },
      { label: "Fee Balance", value: "KES 12,500", note: "Due 15 Jan", icon: "wallet", tone: "red" },
    ],
    table: {
      title: "Recent Results",
      page: "results",
      columns: ["Subject", "Assessment", "Level", "Score", "Date"],
      rows: [
        ["Mathematics", "End term", { badge: "Meeting", tone: "blue" }, "74/100", "12 Nov 2026"],
        ["English", "End term", { badge: "Exceeding", tone: "green" }, "86/100", "12 Nov 2026"],
        ["Kiswahili", "End term", { badge: "Meeting", tone: "blue" }, "78/100", "11 Nov 2026"],
        ["Integrated Science", "End term", { badge: "Exceeding", tone: "green" }, "82/100", "11 Nov 2026"],
        ["Social Studies", "End term", { badge: "Approaching", tone: "amber" }, "60/100", "10 Nov 2026"],
      ],
    },
    chart: { title: "Performance Overview", page: "results", caption: "Meeting or above", goodSlices: 2, slices: levels([40, 40, 20, 0]) },
  },
  teacher: {
    stats: [
      { label: "Learners", value: "", note: "In my class", icon: "users", tone: "blue", real: "learners" },
      { label: "Present Today", value: "", note: "", icon: "check", tone: "green", real: "attendance" },
      { label: "To Mark", value: "12", note: "Submissions", icon: "clipboard", tone: "purple" },
      { label: "On a Streak", value: "21", note: "3 or more on time", icon: "flame", tone: "amber" },
      { label: "Need Support", value: "4", note: "Below expectation", icon: "alert", tone: "red" },
    ],
    table: {
      title: "Recent Submissions",
      page: "assignments",
      columns: ["Learner", "Assignment", "Status", "Streak", "Date"],
      rows: [
        ["Amina H.", "Fractions practice", { badge: "On time", tone: "green" }, "9", "12 Nov 2026"],
        ["Brian O.", "Fractions practice", { badge: "On time", tone: "green" }, "4", "12 Nov 2026"],
        ["Cynthia W.", "Insha: Safari yangu", { badge: "Late", tone: "amber" }, "0", "11 Nov 2026"],
        ["David K.", "Fractions practice", { badge: "On time", tone: "green" }, "6", "11 Nov 2026"],
        ["Esther M.", "Plant cell diagram", { badge: "Marked", tone: "blue" }, "7", "10 Nov 2026"],
      ],
    },
    chart: { title: "Class Performance", page: "results", caption: "Meeting or above", goodSlices: 2, slices: levels([24, 45, 21, 10]) },
  },
  admin: {
    stats: [
      { label: "Learners", value: "", note: "Enrolled", icon: "users", tone: "blue", real: "learners" },
      { label: "Staff", value: "", note: "Active accounts", icon: "user", tone: "purple", real: "staff" },
      { label: "Attendance", value: "", note: "", icon: "check", tone: "green", real: "attendance" },
      { label: "Fees Collected", value: "81%", note: "This term", icon: "wallet", tone: "amber" },
      { label: "Classes", value: "", note: "In the school", icon: "book", tone: "red", real: "classes" },
    ],
    table: {
      title: "Recent Admissions",
      page: "learners",
      columns: ["Learner", "Grade", "Status", "Adm. No.", "Date"],
      rows: [], // filled in from Django
    },
    chart: { title: "School Performance", page: "results", caption: "Meeting or above", goodSlices: 2, slices: levels([22, 48, 21, 9]) },
  },
  bursar: {
    stats: [
      { label: "Collected", value: "KES 4.1M", note: "This term", icon: "wallet", tone: "green" },
      { label: "Outstanding", value: "KES 960K", note: "This term", icon: "alert", tone: "red" },
      { label: "Payments", value: "18", note: "Today", icon: "receipt", tone: "blue" },
      { label: "Unmatched", value: "3", note: "Need checking", icon: "search", tone: "amber" },
      { label: "In Arrears", value: "74", note: "Learners", icon: "users", tone: "purple" },
    ],
    table: {
      title: "Recent Payments",
      page: "payments",
      columns: ["Learner", "Method", "Status", "Amount", "Date"],
      rows: [
        ["Amina H.", "M-Pesa", { badge: "Matched", tone: "green" }, "KES 15,000", "12 Nov 2026"],
        ["Unknown", "M-Pesa", { badge: "Unmatched", tone: "red" }, "KES 8,000", "12 Nov 2026"],
        ["Brian O.", "Bank", { badge: "Matched", tone: "green" }, "KES 22,500", "11 Nov 2026"],
        ["David K.", "M-Pesa", { badge: "Matched", tone: "green" }, "KES 5,000", "11 Nov 2026"],
        ["Esther M.", "Cash", { badge: "Matched", tone: "green" }, "KES 3,000", "10 Nov 2026"],
      ],
    },
    chart: {
      title: "Fee Status",
      page: "arrears",
      caption: "Paid in full",
      goodSlices: 1,
      slices: [
        { label: "Paid in full", percent: 82 },
        { label: "Over half paid", percent: 9 },
        { label: "Under half paid", percent: 6 },
        { label: "Nothing paid", percent: 3 },
      ],
    },
  },
};
