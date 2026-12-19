import type { Booking, Dietary, MenuItem } from "./types";

const PAIRS: Record<string, string[]> = {
  Starters: ["Beverages", "Breads", "Main Course"],
  "Main Course": ["Breads", "Rice & Biryani", "Beverages", "Desserts"],
  "Rice & Biryani": ["Breads", "Beverages", "Desserts", "Main Course"],
  Breads: ["Main Course", "Rice & Biryani"],
  Desserts: ["Beverages"],
  Beverages: ["Desserts", "Starters"],
  "Live Counters": ["Beverages", "Breads", "Desserts"],
};

export function dietCompatible(anchor: Dietary, candidate: Dietary) {
  if (anchor === "vegan") return candidate === "vegan";
  if (anchor === "veg") return candidate !== "non_veg";
  return true;
}

function coOrderCounts(anchorName: string, bookings: Booking[]) {
  const counts = new Map<string, number>();
  for (const booking of bookings) {
    if (booking.status === "cancelled") continue;
    const names = booking.items.map((item) => item.item_name);
    if (!names.includes(anchorName)) continue;
    for (const name of names) {
      if (name === anchorName) continue;
      counts.set(name, (counts.get(name) ?? 0) + 1);
    }
  }
  return counts;
}

export function suggestComplements(anchor: MenuItem, menu: MenuItem[], selectedIds: Set<number>, bookings: Booking[], limit = 5) {
  const pairs = new Set(PAIRS[anchor.category_name] ?? []);
  const together = coOrderCounts(anchor.name, bookings);
  return menu
    .filter((item) => item.id !== anchor.id && !selectedIds.has(item.id) && dietCompatible(anchor.dietary, item.dietary))
    .map((item) => {
      let score = (together.get(item.name) ?? 0) * 2;
      if (pairs.has(item.category_name)) score += 3;
      if (score > 0 && item.dietary === anchor.dietary) score += 1;
      return { item, score };
    })
    .filter((row) => row.score > 0)
    .sort((left, right) => right.score - left.score || left.item.display_order - right.item.display_order || left.item.name.localeCompare(right.item.name))
    .slice(0, limit)
    .map((row) => row.item);
}
