import type { Role, User } from "./api";
import type { IconName } from "./Icon";

export type Page = { id: string; label: string; icon: IconName; needsClass?: boolean };

export const roleNames: Record<Role, string> = {
  admin: "Administrator",
  teacher: "Teacher",
  bursar: "Bursar",
  parent: "Parent",
};

const home: Page = { id: "dashboard", label: "Dashboard", icon: "home" };

const menus: Record<Role, Page[]> = {
  admin: [
    home,
    { id: "learners", label: "Learners", icon: "users" },
    { id: "classes", label: "Classes", icon: "book" },
    { id: "people", label: "Staff & Parents", icon: "user" },
    { id: "timetable", label: "Timetable", icon: "calendar" },
    { id: "attendance", label: "Attendance", icon: "check" },
    { id: "results", label: "Results", icon: "chart" },
    { id: "fees", label: "Fees", icon: "wallet" },
    { id: "ai-helper", label: "AI Helper", icon: "spark" },
    { id: "sms", label: "SMS", icon: "message" },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
    { id: "settings", label: "School Settings", icon: "cap" },
  ],
  teacher: [
    home,
    // needsClass: only for a teacher who is class teacher of a stream.
    { id: "my-class", label: "My Class", icon: "users", needsClass: true },
    { id: "timetable", label: "Timetable", icon: "calendar" },
    { id: "attendance", label: "Attendance", icon: "check", needsClass: true },
    { id: "assignments", label: "Assignments", icon: "clipboard" },
    { id: "results", label: "Marks", icon: "chart" },
    { id: "ai-helper", label: "AI Helper Logs", icon: "spark" },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
  ],
  bursar: [
    home,
    { id: "fee-structures", label: "Fee Structures", icon: "clipboard" },
    { id: "accounts", label: "Learner Accounts", icon: "receipt" },
    { id: "payments", label: "Payments", icon: "wallet" },
    { id: "arrears", label: "Arrears", icon: "alert" },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
  ],
  parent: [
    home,
    { id: "children", label: "My Children", icon: "users" },
    { id: "timetable", label: "Timetable", icon: "calendar" },
    { id: "attendance", label: "Attendance", icon: "check" },
    { id: "assignments", label: "Assignments", icon: "clipboard" },
    { id: "results", label: "Results", icon: "chart" },
    { id: "fees", label: "Fees", icon: "wallet" },
    { id: "ai-helper", label: "AI Homework Helper", icon: "spark" },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
  ],
};

// The menu for one user. A subject teacher without a class of their own
// doesn't get the class pages. (Django refuses them too.)
export function pagesFor(user: User): Page[] {
  return menus[user.role].filter((p) => !p.needsClass || user.is_class_teacher);
}
