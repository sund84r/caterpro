import { clearSession, readSession } from "./session";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const token = readSession()?.token;
  try {
    response = await fetch(path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError("Cannot reach the CaterPro API. Start the backend on port 8000.", 0);
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    const message = messageFromDetail(body?.detail);
    if (response.status === 401 && token && !path.startsWith("/api/auth/login")) {
      clearSession();
    }
    throw new ApiError(message, response.status);
  }
  return response.json() as Promise<T>;
}

function messageFromDetail(detail: unknown): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  const first = Array.isArray(detail) ? detail[0] : null;
  if (!first || typeof first !== "object") return "The request was not accepted.";
  const item = first as { loc?: unknown; type?: unknown; msg?: unknown };
  const loc = Array.isArray(item.loc) ? item.loc.map(String) : [];
  const field = loc[loc.length - 1] ?? "";
  if (field === "password") return "Use at least 8 characters.";
  if (field === "name") return "Enter your name.";
  if (field === "phone" || field === "contact_phone") return "Enter a 10-digit mobile number.";
  if (field === "venue_address") return "Enter the venue address.";
  if (field === "guest_count") return "Enter the guest count.";
  if (typeof item.msg === "string" && item.msg.trim()) return item.msg;
  return "The request was not accepted.";
}

export function rupees(value: number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

export function longDate(iso: string) {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

export function formatTime(value: string) {
  const [hourText, minute] = value.split(":");
  const hour = Number(hourText);
  if (!Number.isFinite(hour) || minute == null) return value;
  const suffix = hour >= 12 ? "PM" : "AM";
  const hour12 = hour % 12 || 12;
  return `${hour12}:${minute} ${suffix}`;
}

export function unitPrice(price: number, unit: string) {
  return `${rupees(price)} / ${unit}`;
}

export const DIETARY_LABEL: Record<string, string> = {
  veg: "Veg",
  non_veg: "Non-veg",
  vegan: "Vegan",
};

export const STATUS_LABEL: Record<string, string> = {
  pending: "Pending",
  confirmed: "Confirmed",
  preparing: "Preparing",
  dispatched: "Dispatched",
  completed: "Completed",
  cancelled: "Cancelled",
};
