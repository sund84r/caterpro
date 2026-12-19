import type { Booking, Category, MenuItem } from "./types";

const CACHE_KEY = "caterpro.cache.v1";
const TEMPLATE_KEY = "caterpro.templates.v1";

export type MenuTemplate = {
  name: string;
  lines: { id: number; quantity: number }[];
};

type CacheShape = {
  items?: MenuItem[];
  categories?: Category[];
  bookings?: Booking[];
};

export function readCache(): CacheShape {
  try {
    const raw = localStorage.getItem(CACHE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as CacheShape;
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

export function writeCache(patch: CacheShape) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify({ ...readCache(), ...patch }));
  } catch {
    /* private mode or a full disk */
  }
}

export function readTemplates(): MenuTemplate[] {
  try {
    const raw = localStorage.getItem(TEMPLATE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as MenuTemplate[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveTemplate(template: MenuTemplate) {
  const next = [template, ...readTemplates().filter((row) => row.name !== template.name)].slice(0, 12);
  try {
    localStorage.setItem(TEMPLATE_KEY, JSON.stringify(next));
  } catch {
    /* private mode or a full disk */
  }
  return next;
}

export function trendingNames(bookings: Booking[], limit = 5) {
  const counts = new Map<string, number>();
  for (const booking of bookings) {
    if (booking.status === "cancelled") continue;
    for (const item of booking.items) {
      counts.set(item.item_name, (counts.get(item.item_name) ?? 0) + item.quantity);
    }
  }
  return [...counts.entries()]
    .sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]))
    .slice(0, limit)
    .map(([name]) => name);
}

export function repeatedNames(bookings: Booking[]) {
  const orders = new Map<string, number>();
  for (const booking of bookings) {
    if (booking.status === "cancelled") continue;
    for (const name of new Set(booking.items.map((item) => item.item_name))) {
      orders.set(name, (orders.get(name) ?? 0) + 1);
    }
  }
  return [...orders.entries()]
    .filter((entry) => entry[1] >= 2)
    .sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]))
    .map(([name]) => name);
}
