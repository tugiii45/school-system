// All communication with Django goes through this file.
const API = "http://localhost:8000/api";

export type Role = "admin" | "teacher" | "bursar" | "parent";
export type User = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  role: Role;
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
