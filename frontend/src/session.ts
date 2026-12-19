import { useEffect, useState } from "react";
import type { Role } from "./types";

export type Session = {
  token: string;
  role: Role;
  name: string;
  phone: string;
};

const KEY = "caterpro.session";

export function readSession(): Session | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<Session>;
    if (!parsed.token || !parsed.role || !parsed.name || !parsed.phone) return null;
    return { token: parsed.token, role: parsed.role, name: parsed.name, phone: parsed.phone };
  } catch {
    return null;
  }
}

export function saveSession(session: Session) {
  localStorage.setItem(KEY, JSON.stringify(session));
  window.dispatchEvent(new Event("caterpro-session"));
}

export function clearSession() {
  localStorage.removeItem(KEY);
  window.dispatchEvent(new Event("caterpro-session"));
}

export function homeFor(role: Role) {
  return role === "customer" ? "/" : "/staff";
}

export function pathAllowed(role: Role, path: string) {
  const clean = path.split("?")[0].split("#")[0];
  if (!clean.startsWith("/") || clean.startsWith("//") || clean === "/login") return false;
  if (role === "customer") {
    return clean === "/" || clean === "/catalog" || clean === "/book" || clean === "/bookings";
  }
  return clean === "/" || clean === "/catalog" || clean === "/staff" || clean === "/staff/catalog";
}

export function useSession() {
  const [session, setSession] = useState<Session | null>(() => readSession());
  useEffect(() => {
    const sync = () => setSession(readSession());
    window.addEventListener("caterpro-session", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("caterpro-session", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  return session;
}
