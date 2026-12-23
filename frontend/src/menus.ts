import type { Role } from "./api";
import type { IconName } from "./Icon";

export type Page = { id: string; label: string; icon: IconName; stage?: number };

export const roleNames: Record<Role, string> = {
  admin: "Administrator",
  teacher: "Teacher",
  bursar: "Bursar",
  parent: "Parent",
};

const home: Page = { id: "dashboard", label: "Dashboard", icon: "home" };

// "stage" marks a page that is not built yet, and says when it will be.
export const menus: Record<Role, Page[]> = {
  admin: [
    home,
    { id: "learners", label: "Learners", icon: "users" },
    { id: "classes", label: "Classes", icon: "book" },
    { id: "people", label: "Staff & Parents", icon: "user" },
    { id: "attendance", label: "Attendance", icon: "check" },
    { id: "results", label: "Results", icon: "chart", stage: 6 },
    { id: "fees", label: "Fees", icon: "wallet", stage: 7 },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
    { id: "settings", label: "School Settings", icon: "cap" },
  ],
  teacher: [
    home,
    { id: "my-class", label: "My Class", icon: "users" },
    { id: "attendance", label: "Attendance", icon: "check" },
    { id: "assignments", label: "Assignments", icon: "clipboard", stage: 4 },
    { id: "results", label: "Marks", icon: "chart", stage: 6 },
    { id: "ai-helper", label: "AI Helper Logs", icon: "spark", stage: 8 },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
  ],
  bursar: [
    home,
    { id: "fee-structures", label: "Fee Structures", icon: "clipboard", stage: 7 },
    { id: "invoices", label: "Invoices", icon: "receipt", stage: 7 },
    { id: "payments", label: "Payments", icon: "wallet", stage: 7 },
    { id: "arrears", label: "Arrears", icon: "alert", stage: 7 },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
  ],
  parent: [
    home,
    { id: "children", label: "My Children", icon: "users" },
    { id: "attendance", label: "Attendance", icon: "check" },
    { id: "assignments", label: "Assignments", icon: "clipboard", stage: 4 },
    { id: "results", label: "Results", icon: "chart", stage: 6 },
    { id: "fees", label: "Fees", icon: "wallet", stage: 7 },
    { id: "ai-helper", label: "AI Homework Helper", icon: "spark", stage: 8 },
    { id: "notices", label: "Notice Board", icon: "megaphone" },
  ],
};
