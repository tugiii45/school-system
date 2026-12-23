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
};

async function request(path: string, options: RequestInit) {
  try {
    return await fetch(API + path, options);
  } catch {
    throw new Error("Can't reach the server. Is Django running?");
  }
}

function postJson(path: string, body: object) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function login(username: string, password: string): Promise<User> {
  const res = await postJson("/login/", { username, password });
  if (res.status === 401) throw new Error("Wrong username or password.");
  if (!res.ok) throw new Error("Something went wrong. Please try again.");
  const data = await res.json();
  localStorage.setItem("access", data.access);
  localStorage.setItem("refresh", data.refresh);
  const user = await getMe();
  if (!user) throw new Error("Logged in, but your details could not be loaded.");
  return user;
}

export function logout() {
  localStorage.removeItem("access");
  localStorage.removeItem("refresh");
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
  const send = () => {
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${localStorage.getItem("access")}`);
    return request(path, { ...options, headers });
  };
  let res = await send();
  if (res.status === 401 && (await refreshToken())) res = await send();
  return res;
}

export async function getMe(): Promise<User | null> {
  if (!localStorage.getItem("access")) return null;
  const res = await apiFetch("/me/");
  return res.ok ? res.json() : null;
}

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
export async function api<T>(path: string, method = "GET", body?: object): Promise<T> {
  const res = await apiFetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(errorText(data));
  return data as T;
}
