// The school's name and logo, for the sidebar, the login page and the browser tab.
// Django gives them without a login, because the login page needs them too.
import { useSyncExternalStore } from "react";
import { API } from "./api";
import turevia from "./assets/turevia.svg";

type Brand = { name: string; logo: string }; // logo changes with every new picture, and is empty without one

function saved(): Brand {
  try {
    const brand = JSON.parse(localStorage.getItem("brand") ?? "null");
    if (typeof brand?.name === "string" && typeof brand?.logo === "string") return brand;
  } catch {
    // Use the usual name below.
  }
  return { name: "Turevia Academy", logo: "" };
}

let brand = saved();
let broken = ""; // a logo that could not be loaded, for example without internet
const listeners = new Set<() => void>();

// The uploaded logo, or else our own. Another school without a logo gets the cap (empty).
function picture() {
  if (brand.logo && brand.logo !== broken) return `${API}/brand/logo/?v=${encodeURIComponent(brand.logo)}`;
  return /turevia/i.test(brand.name) ? turevia : "";
}

function show() {
  document.title = brand.name;
  document.querySelector<HTMLLinkElement>("link[rel=icon]")?.setAttribute("href", picture() || "/cap.svg");
  listeners.forEach((tell) => tell());
}

export async function loadBrand() {
  show();
  try {
    const res = await fetch(`${API}/brand/`);
    if (!res.ok) return;
    const { name, logo }: Brand = await res.json();
    brand = { name, logo };
    localStorage.setItem("brand", JSON.stringify(brand));
    broken = "";
    show();
  } catch {
    // No internet: keep the name and logo from last time.
  }
}

export function logoFailed() {
  broken = brand.logo;
  show();
}

const listen = (tell: () => void) => {
  listeners.add(tell);
  return () => listeners.delete(tell);
};
export const useLogo = () => useSyncExternalStore(listen, picture);
export const useSchoolName = () => useSyncExternalStore(listen, () => brand.name);
