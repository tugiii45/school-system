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
  two_step: boolean;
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

export type School = {
  name: string;
  phone: string;
  email: string;
  address: string;
  motto: string;
  payment_details: string;
  has_logo: boolean;
};

export type Term = {
  id: number;
  name: string;
  year: number;
  number: number;
  start_date: string;
  end_date: string;
  is_current: boolean;
};

// One number on the dashboard, with the words under it.
export type Figure = { value: string; note: string };

export type Summary = {
  term: string;
  learners?: number;
  staff?: number;
  classes?: number;
  attendance?: Figure;
  to_mark?: Figure;
  streak?: Figure;
  due?: Figure;
  submissions?: {
    id: number;
    learner: string;
    title: string;
    subject: string;
    status: "Marked" | "Late" | "On time";
    submitted_at: string;
  }[];
  average?: Figure;
  need_support?: Figure;
  performance?: { label: string; percent: number }[];
  results?: {
    child: string;
    subject: string;
    exam: string;
    percent: number;
    level: LevelResult | null;
  }[];
  fee_balance?: Figure;
  fees_collected?: Figure;
  collected?: Figure;
  outstanding?: Figure;
  payments_today?: Figure;
  unmatched?: Figure;
  in_arrears?: Figure;
  payments?: { id: number; learner: string; method: string; matched: boolean; amount: string; paid_at: string }[];
  badges?: { id: number; name: string; badge: number; date: string }[];
  worries?: number;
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
  ai_helper: boolean;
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

export type Level = { position: number; code: string; name: string; min_percent: number };
export type LevelResult = { position: number; code: string; name: string };

export type Exam = { id: number; name: string; term: number; term_name: string; is_published: boolean };

export type SheetData = {
  can_edit: boolean;
  out_of: number;
  saved_by: string;
  saved_at: string | null;
  learners: { id: number; name: string; admission_number: string; score: number | null; absent: boolean }[];
};

// One learner's results for one term.
export type Result = {
  rows: {
    subject: string;
    scores: Record<number, number | null>; // by exam. null means absent
    average: number | null;
    level: LevelResult | null;
  }[];
  average: number | null;
  level: LevelResult | null;
  teacher_comment: string;
  head_comment: string;
};

export type ClassResults = { exams: Exam[]; learners: (Result & { id: number; name: string })[] };

export type ChildReports = {
  id: number;
  name: string;
  reports: (Result & { term: number; term_name: string; exams: Exam[] })[];
};

// Money comes from Django as text, such as "1500.50", so no cents are lost.
export type FeeItem = { id: number; term: number; grade: number; name: string; amount: string; is_billed: boolean };

export type Balance = { charged: string; paid: string; balance: string };

export type FeeAccount = Balance & {
  id: number;
  name: string;
  admission_number: string;
  classroom_name: string;
  status: string;
  phones: string[];
};

// A charge has a plus amount. A payment or discount has a minus amount.
export type LedgerEntry = { date: string; text: string; amount: string; balance: string; payment: number | null };

export type AccountDetail = Balance & { entries: LedgerEntry[] };

export type Payment = {
  id: number;
  receipt_number: string;
  learner: number | null;
  learner_name: string;
  amount: string;
  method: "mpesa" | "bank" | "cash";
  method_name: string;
  reference: string;
  paid_at: string;
  payer: string;
  account_typed: string;
  is_test: boolean;
  reversed_at: string | null;
  log: { text: string; at: string; by: string }[];
};

export type PromptStatus = {
  id: number;
  status: "pending" | "paid" | "failed";
  message: string;
  amount: number;
  payment: number | null;
};

export type ChildFeesData = {
  mpesa_ready: boolean;
  test_mode: boolean;
  paybill: string;
  phone: string;
  children: (AccountDetail & { id: number; name: string; admission_number: string; waiting: number[] })[];
};

// The AI homework helper.
export type HelperQuestion = { id: number; question: string; answer: string; asked_at: string };

export type HelperState = {
  blocked: string; // why the child can't use it, or empty
  left: number;
  practice: boolean;
  questions: HelperQuestion[];
  safe_reply: string; // shown once, after a worrying message
};

export type HelperChat = {
  id: string;
  learner_name: string;
  classroom_name: string;
  subject: string;
  title: string;
  last_at: string;
  questions: HelperQuestion[];
};

export type Worry = {
  id: number;
  learner_name: string;
  classroom_name: string;
  question: string;
  asked_at: string;
  followed_up_at: string | null;
  followed_up_by: string;
};

export type ChildHelperData = {
  id: number;
  name: string;
  first_name: string;
  is_active: boolean;
  has_consent: boolean;
  allowed: boolean;
  chats: HelperChat[];
};

export type HelperSettings = { is_on: boolean; daily_limit: number; service: "practice" | "ollama" | "claude" };

// Adding families.
export type NewLogin = { name: string; username: string; password: string };

export type ImportResult = {
  learners: number;
  new_parents: number;
  known_parents: number;
  without_parent: number;
  without_email: number;
  already_here: number;
  new_classes: string[];
  problem_count: number;
  problems: { row: number; text: string }[];
  logins: string | null; // an Excel file as text, only after saving
};

// SMS to parents.
export type SmsSettings = {
  absence: boolean;
  payment: boolean;
  reminder: boolean;
  reset: boolean;
  mode: "practice" | "sandbox" | "test" | "live" | "blocked";
  test_number: string;
  test_limit: number;
  sent_this_month: number;
};

export type SmsMessage = {
  id: number;
  kind_name: string;
  status: "waiting" | "sending" | "practice" | "sent" | "failed";
  status_name: string;
  person_name: string;
  learner_name: string;
  phone: string;
  sent_to: string;
  text: string;
  problem: string;
  parts: number;
  can_retry: boolean;
  created_at: string;
};

export type ReminderPlan = {
  mode: SmsSettings["mode"];
  learners: number;
  messages: number;
  reminded: number;
  no_phone: number;
  example: string;
};

// The timetable.
export type Period = { id: number; name: string; start: string; end: string; is_break: boolean };
export type LessonTime = Period & { lesson_count: number };

export type Week = {
  periods: Period[];
  lessons: { day: number; period: number; name: string; note: string }[];
};

export type TeacherWeeks = { mine: Week; classes: { id: number; name: string; week: Week }[] };

export type ChildWeek = {
  id: number;
  name: string;
  classroom: number | null;
  classroom_name: string;
  week: Week | null;
};

export type TimetableOverview = {
  places: number;
  classes: { id: number; name: string; lessons: number }[];
  teachers: { id: number; name: string; lessons: number }[];
  clashes: { teacher: string; day: string; period: string; classes: string[] }[];
  no_teacher: string[];
};

export type ClassTimetable = {
  id: number;
  name: string;
  periods: Period[];
  lessons: { day: number; period: number; subject: number | null; title: string }[];
  subjects: { id: number; name: string; teacher: number | null; teacher_name: string }[];
  busy: Record<number, Record<string, string>>; // {teacher: {"day-period": class}}
};
