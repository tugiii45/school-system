import type { AttendanceStatus } from "./types";
import type { Tone } from "./sampleData";

// The four choices on the register, with the badge colour of each.
export const statuses: { id: AttendanceStatus; label: string; tone: Tone }[] = [
  { id: "present", label: "Present", tone: "green" },
  { id: "late", label: "Late", tone: "amber" },
  { id: "absent", label: "Absent", tone: "red" },
  { id: "excused", label: "Excused", tone: "blue" },
];
