// Attendance without internet. Two things are kept on the teacher's device:
//   classes: names and admission numbers in the teacher's own classes, nothing else
//   waiting: registers that were marked but not sent yet
// Each teacher has their own copy, and logging out removes it.
import { useSyncExternalStore } from "react";
import { api, OfflineError, RefusedError } from "./api";
import type { AttendanceStatus, ClassDay, RegisterData } from "./types";

export type SavedClass = { id: number; name: string; learners: { id: number; name: string; admission_number: string }[] };

export type Waiting = {
  classroom: number;
  className: string;
  date: string;
  marks: { learner: number; status: AttendanceStatus; note: string }[];
  base: string | null; // the saved_at of the register the teacher was looking at
  markedAt: string;
  problem?: "conflict" | "refused";
  message?: string;
};

type Store = { classes: SavedClass[]; waiting: Waiting[] };

const PREFIX = "offline-";
const empty: Store = { classes: [], waiting: [] };
const listeners = new Set<() => void>();
const parsed = new Map<number, { text: string | null; store: Store }>();

function read(userId: number): Store {
  const text = localStorage.getItem(PREFIX + userId);
  const last = parsed.get(userId);
  if (last && last.text === text) return last.store; // the same object, so React doesn't redraw
  const store: Store = text ? JSON.parse(text) : empty;
  parsed.set(userId, { text, store });
  return store;
}

function write(userId: number, store: Store) {
  localStorage.setItem(PREFIX + userId, JSON.stringify(store)); // throws if the device is full
  listeners.forEach((tell) => tell());
}

function subscribe(tell: () => void) {
  listeners.add(tell);
  window.addEventListener("storage", tell); // changes made in another tab
  return () => {
    listeners.delete(tell);
    window.removeEventListener("storage", tell);
  };
}

export const useOffline = (userId: number) => useSyncExternalStore(subscribe, () => read(userId));

export const waitingCount = (userId: number) => read(userId).waiting.length;

const same = (a: { classroom: number; date: string }, b: { classroom: number; date: string }) =>
  a.classroom === b.classroom && a.date === b.date;

export function keepWaiting(userId: number, item: Waiting) {
  const store = read(userId);
  write(userId, { ...store, waiting: [...store.waiting.filter((w) => !same(w, item)), item] });
}

export function dropWaiting(userId: number, item: { classroom: number; date: string }) {
  const store = read(userId);
  if (store.waiting.some((w) => same(w, item))) {
    write(userId, { ...store, waiting: store.waiting.filter((w) => !same(w, item)) });
  }
}

export function forget(userId: number) {
  localStorage.removeItem(PREFIX + userId);
  listeners.forEach((tell) => tell());
}

const savedKeys = () => Object.keys(localStorage).filter((key) => key.startsWith(PREFIX));

export const anyWaiting = () => savedKeys().some((key) => read(Number(key.slice(PREFIX.length))).waiting.length > 0);

export const sendRegister = (item: Pick<Waiting, "classroom" | "date" | "marks" | "base">) =>
  api("/attendance/register/", "POST", { classroom: item.classroom, date: item.date, marks: item.marks, base: item.base }, 15);

// Saves the class lists while there is internet, ready for when there isn't.
export async function prepare(userId: number) {
  const days = await api<ClassDay[]>("/attendance/classes/", "GET", undefined, 15);
  const classes = await Promise.all(
    days.map(async ({ id, name }): Promise<SavedClass> => {
      const register = await api<RegisterData>(`/attendance/register/?classroom=${id}`, "GET", undefined, 15);
      return {
        id,
        name,
        learners: register.learners.map((l) => ({ id: l.id, name: l.name, admission_number: l.admission_number })),
      };
    }),
  );
  write(userId, { ...read(userId), classes });
  // On a shared device, remove other teachers' class lists. Their unsent registers stay.
  for (const key of savedKeys()) {
    const other = Number(key.slice(PREFIX.length));
    if (other === userId) continue;
    const { waiting } = read(other);
    if (waiting.length) write(other, { classes: [], waiting });
    else forget(other);
  }
}

let sending = false;

// Sends everything that waits. Returns how many registers were sent.
export async function sendWaiting(userId: number): Promise<number> {
  if (sending) return 0;
  sending = true;
  let sent = 0;
  try {
    for (const item of read(userId).waiting) {
      if (item.problem) continue; // the teacher must look at this one first
      try {
        await sendRegister(item);
        const now = read(userId).waiting.find((w) => same(w, item));
        // Keep it if the teacher changed the marks while this was being sent.
        if (now?.markedAt === item.markedAt) {
          dropWaiting(userId, item);
          sent++;
        }
      } catch (err) {
        if (err instanceof OfflineError) break;
        if (!(err instanceof RefusedError) || err.status === 401 || err.status >= 500) break; // try again later
        keepWaiting(userId, {
          ...item,
          problem: err.status === 409 ? "conflict" : "refused",
          message: err.message,
        });
      }
    }
  } finally {
    sending = false;
  }
  return sent;
}
