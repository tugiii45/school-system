// The shapes of the data Django sends. They match school/serializers.py.
import type { Role } from "./api";

export type Account = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  role: Role;
  is_active: boolean;
};

export type Classroom = {
  id: number;
  name: string;
  grade: number;
  stream: string;
  class_teacher: number | null;
  class_teacher_name: string;
  learner_count: number;
  subject_teachers: { subject: number; subject_name: string; teacher: number; teacher_name: string }[];
};

export type Subject = { id: number; name: string };

// The classes and subjects a teacher can set homework for.
export type TeachingChoice = { id: number; name: string; subjects: Subject[] };

export type Guardianship = {
  id: number;
  parent: number;
  parent_name: string;
  phone: string;
  relationship: string;
  consent_at: string | null;
};

// What a class teacher sees.
export type ClassListLearner = {
  id: number;
  admission_number: string;
  full_name: string;
  gender: "F" | "M";
  classroom_name: string;
  status: "active" | "transferred" | "completed";
  guardianships: Guardianship[];
};

// What an administrator sees.
export type Learner = ClassListLearner & {
  first_name: string;
  middle_name: string;
  last_name: string;
  date_of_birth: string | null;
  kemis_number: string;
  classroom: number | null;
  admitted_on: string;
};

// What a parent sees.
export type Child = {
  id: number;
  full_name: string;
  admission_number: string;
  status: string;
  relationship: string;
  classroom_name: string;
  class_teacher_name: string;
  consent_at: string | null;
};

export type Notice = {
  id: number;
  title: string;
  body: string;
  audience: "everyone" | "staff" | "parents";
  created_at: string;
};

export type School = { name: string; phone: string; email: string; address: string };

export type Term = {
  id: number;
  name: string;
  year: number;
  number: number;
  start_date: string;
  end_date: string;
  is_current: boolean;
};

export type Summary = {
  term: string;
  learners?: number;
  staff?: number;
  classes?: number;
  attendance?: { value: string; note: string };
  to_mark?: { value: string; note: string };
  streak?: { value: string; note: string };
  due?: { value: string; note: string };
  submissions?: {
    id: number;
    learner: string;
    title: string;
    subject: string;
    status: "Marked" | "Late" | "On time";
    submitted_at: string;
  }[];
  badges?: { id: number; name: string; badge: number; date: string }[];
  absences?: { id: number; name: string; date: string; note: string }[];
  admissions?: {
    id: number;
    name: string;
    classroom: string;
    status: string;
    admission_number: string;
    admitted_on: string;
  }[];
};

export type AttendanceStatus = "present" | "late" | "absent" | "excused";

// One class on one day.
export type ClassDay = Record<AttendanceStatus, number> & {
  id: number;
  name: string;
  learner_count: number;
};

export type RegisterData = {
  can_edit: boolean;
  saved_by: string;
  saved_at: string | null;
  learners: {
    id: number;
    name: string;
    admission_number: string;
    status: AttendanceStatus | "";
    note: string;
  }[];
};

export type ChildDays = {
  id: number;
  name: string;
  period: string;
  percent: number | null;
  counts: Record<AttendanceStatus, number>;
  days: { date: string; status: AttendanceStatus; note: string }[];
};

export type Submission = {
  id: number;
  text: string;
  has_pdf: boolean;
  submitted_at: string;
  is_late: boolean;
  can_replace: boolean;
  score: number | null;
  feedback: string;
  marked_at: string | null;
};

// What a teacher sees.
export type Assignment = {
  id: number;
  classroom: number;
  classroom_name: string;
  subject: number;
  subject_name: string;
  title: string;
  instructions: string;
  has_pdf: boolean;
  due_date: string;
  max_marks: number | null;
  learner_count: number;
  submitted_count: number;
  to_mark_count: number;
};

export type ClassWork = {
  learner: number;
  name: string;
  submission: Submission | null;
  is_excused: boolean;
  excused_by_teacher: boolean; // false when the register excused them
};

// See the rules in streaks/rules.py.
export type Streak = {
  current: number;
  best: number;
  freezes_left: number;
  badges: number[];
  next_badge: number | null;
  history: { title: string; due_date: string; result: "on_time" | "excused" | "freeze" | "missed" }[];
};

export type ClassStreak = { learner: number; current: number; best: number };

// What a child and their parent see.
export type Homework = {
  id: number;
  subject: string;
  title: string;
  instructions: string;
  has_pdf: boolean;
  due_date: string;
  is_past_due: boolean;
  is_excused: boolean;
  max_marks: number | null;
  submission: Submission | null;
};

export type ChildHomework = {
  id: number;
  name: string;
  first_name: string;
  is_active: boolean;
  has_pin: boolean;
  has_consent: boolean;
  streak: Streak;
  assignments: Homework[];
};

export type Student = {
  first_name: string;
  full_name: string;
  classroom_name: string;
  school_name: string;
};
