// All communication with Django goes through this file.
const API = "http://localhost:8000/api";

export type Role = "admin" | "teacher" | "bursar" | "parent";
export type User = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  role: Role;
  school_name: string;
  is_class_teacher: boolean;
  must_change_password: boolean;
};

// Thrown when Django can't be reached, so pages can tell "no internet" from other problems.
export class OfflineError extends Error {}

// Django answered, but said no.
export class RefusedError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request(path: string, options: RequestInit) {
  try {
    return await fetch(API + path, options);
  } catch {
    throw new OfflineError("Can't reach the server. Check your internet connection.");
  }
}

function postJson(path: string, body: object) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

// The student view keeps its own token, and it can't be used for anything else.
export const inStudentView = () => localStorage.getItem("student") !== null;

export async function enterStudentView(childId: number, pin: string) {
  const data = await api<{ token: string }>(`/student/children/${childId}/enter/`, "POST", { pin });
  logout(); // the parent's own login must not stay on the child's screen
  localStorage.setItem("student", data.token);
}

// Thrown when the password is right, but the account also needs a code from the phone.
export class CodeNeededError extends Error {}

export async function login(username: string, password: string, code = ""): Promise<User> {
  const res = await postJson("/login/", { username, password, code });
  const data = await res.json().catch(() => null);
  if (data?.needs_code) throw new CodeNeededError(data.detail);
  if (!res.ok) throw new Error(data?.detail ?? "Something went wrong. Please try again.");
  localStorage.setItem("access", data.access);
  localStorage.setItem("refresh", data.refresh);
  const user = await getMe();
  if (!user) throw new Error("Logged in, but your details could not be loaded.");
  return user;
}

// "Forgot your password?" These work without a login.
async function publicPost<T>(path: string, body: object): Promise<T> {
  const res = await postJson(path, body);
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(errorText(data));
  return data;
}

export async function forgotInfo(): Promise<{ on: boolean; practice: boolean }> {
  const res = await request("/forgot/", {});
  return res.ok ? await res.json() : { on: false, practice: false };
}

export const askForCode = (username: string) => publicPost("/forgot/", { username });

// Returns the username to log in with.
export async function resetPassword(username: string, code: string, new_password: string) {
  return (await publicPost<{ username: string }>("/forgot/reset/", { username, code, new_password })).username;
}

// Every other device is logged out, so this one gets a new login from Django.
export async function changePassword(new_password: string, current_password?: string): Promise<User> {
  const tokens = await api<{ access: string; refresh: string }>("/me/password/", "POST", { new_password, current_password });
  localStorage.setItem("access", tokens.access);
  localStorage.setItem("refresh", tokens.refresh);
  const user = await getMe();
  if (!user) throw new Error("Your password was changed. Refresh the page and log in with it.");
  return user;
}

export function logout() {
  localStorage.removeItem("access");
  localStorage.removeItem("refresh");
  localStorage.removeItem("student");
  localStorage.removeItem("me");
}

// The access token lasts a few minutes. This quietly gets a new one.
async function refreshToken() {
  const refresh = localStorage.getItem("refresh");
  if (!refresh) return false;
  const res = await postJson("/refresh/", { refresh });
  if (!res.ok) return false;
  localStorage.setItem("access", (await res.json()).access);
  return true;
}

// Use this for every request that needs a logged-in user.
export async function apiFetch(path: string, options: RequestInit = {}) {
  const student = localStorage.getItem("student");
  const send = () => {
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${student ?? localStorage.getItem("access")}`);
    return request(path, { ...options, headers });
  };
  let res = await send();
  if (res.status === 401 && !student && (await refreshToken())) res = await send();
  return res;
}

export async function getMe(): Promise<User | null> {
  if (!localStorage.getItem("access")) return null;
  const res = await apiFetch("/me/", { signal: AbortSignal.timeout(10_000) });
  if (!res.ok) return null;
  const user: User = await res.json();
  localStorage.setItem("me", JSON.stringify(user));
  localStorage.setItem("school", user.school_name);
  return user;
}

// Who was logged in last, for opening the app without internet.
export function savedUser(): User | null {
  const text = localStorage.getItem("refresh") && localStorage.getItem("me");
  return text ? JSON.parse(text) : null;
}

// For the login page. A new device knows the name after the first login.
export const schoolName = () => localStorage.getItem("school") || "Turevia Academy";

// Turns Django's error reply into one sentence a person can read.
function errorText(data: unknown): string {
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(errorText).join(" ");
  if (data && typeof data === "object") {
    return Object.entries(data)
      .map(([field, value]) => {
        const text = errorText(value);
        if (field === "detail" || field === "non_field_errors") return text;
        const label = field.replaceAll("_", " ");
        return `${label.charAt(0).toUpperCase()}${label.slice(1)}: ${text}`;
      })
      .join(" ");
  }
  return "Something went wrong. Please try again.";
}

// The usual way to talk to Django, for example:
//   api<Learner[]>("/learners/")
//   api("/learners/", "POST", { first_name: "Amina" })
// On weak signal, "seconds" stops the wait and treats it as no internet.
export async function api<T>(path: string, method = "GET", body?: object, seconds?: number): Promise<T> {
  const isForm = body instanceof FormData; // used when sending files
  const res = await apiFetch(path, {
    method,
    headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
    body: isForm ? body : body ? JSON.stringify(body) : undefined,
    signal: seconds ? AbortSignal.timeout(seconds * 1000) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (res.status >= 502 && res.status <= 504) throw new OfflineError("The server is not answering right now.");
  if (res.status === 401 && !inStudentView()) {
    throw new RefusedError("Your login has ended. Refresh the page and log in again.", 401);
  }
  if (!res.ok) throw new RefusedError(errorText(data), res.status);
  return data as T;
}

// Saves a file on the computer.
export function saveFile(file: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

// PDFs are private, so they are fetched with the login and then shown in a new tab.
export async function openPdf(path: string) {
  // The tab must open right away, or the browser treats it as a pop-up and blocks it.
  const tab = window.open("", "_blank");
  try {
    const res = await apiFetch(path);
    if (!res.ok) throw new Error("This file could not be opened.");
    const url = URL.createObjectURL(await res.blob());
    if (tab) tab.location.href = url;
    else window.location.href = url;
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (err) {
    tab?.close();
    throw err;
  }
}
