import { repeatedNames, trendingNames } from "./menuCache";
import { suggestComplements } from "./suggestions";
import type { Booking, MenuItem } from "./types";

export type PlanDish = {
  id: number;
  name: string;
  category: string;
  price: number;
  unit: string;
  reason: string;
};

export type MenuPlan = {
  reply: string;
  suggestions: PlanDish[];
  followUp: string;
};

type PlanInput = {
  message: string;
  menu: MenuItem[];
  selectedIds: number[];
  guestCount: number;
  budgetTotal: number | null;
  bookings: Booking[];
};

function dish(item: MenuItem, reason: string): PlanDish {
  return {
    id: item.id,
    name: item.name,
    category: item.category_name,
    price: item.price,
    unit: item.unit,
    reason,
  };
}

function byName(menu: MenuItem[], names: string[]) {
  const lookup = new Map(menu.map((item) => [item.name.toLowerCase(), item]));
  const found: MenuItem[] = [];
  for (const name of names) {
    const item = lookup.get(name.toLowerCase());
    if (item && !found.some((row) => row.id === item.id)) found.push(item);
  }
  return found;
}

function linesFor(items: MenuItem[], reasonFor: (item: MenuItem) => string) {
  return items.slice(0, 5).map((item) => dish(item, reasonFor(item)));
}

function replyFrom(suggestions: PlanDish[]) {
  if (suggestions.length === 0) return "Nothing on the current menu fits that yet.";
  return suggestions
    .map((item) => `${item.name} — ${item.category} — ₹${item.price} / ${item.unit} — ${item.reason}`)
    .join("\n");
}

export function planMenu(input: PlanInput): MenuPlan {
  const text = input.message.toLowerCase();
  const selected = new Set(input.selectedIds);
  const open = input.menu.filter((item) => !selected.has(item.id));
  const perPlate = input.budgetTotal && input.guestCount > 0 ? Math.floor(input.budgetTotal / input.guestCount) : null;
  let suggestions: PlanDish[] = [];
  let followUp = "";

  if (text.includes("trending")) {
    suggestions = linesFor(byName(open, trendingNames(input.bookings)), () => "High-demand dish from your orders");
  } else if (text.includes("past") || text.includes("repeated") || text.includes("template")) {
    const names = repeatedNames(input.bookings);
    const latest = input.bookings.find((booking) => booking.status !== "cancelled");
    const pastNames = names.length > 0 ? names : (latest?.items.map((item) => item.item_name) ?? []);
    suggestions = linesFor(byName(open, pastNames), (item) =>
      names.includes(item.name) ? "You reorder this often" : "From a saved order",
    );
    if (pastNames.length === 0) followUp = "Place one booking first, or tell me the guest count and dietary preference.";
  } else if (text.includes("budget")) {
    if (!input.budgetTotal || input.guestCount < 1) {
      followUp = "What guest count and total budget should I stay inside?";
    }
    const affordable = open
      .filter((item) => (perPlate == null || item.unit === "tray" ? true : item.price <= perPlate))
      .sort((left, right) => left.price - right.price || left.name.localeCompare(right.name));
    let spent = 0;
    const picked: MenuItem[] = [];
    for (const item of affordable) {
      const quantity = item.unit === "tray" ? item.min_quantity : Math.max(item.min_quantity, input.guestCount || item.min_quantity);
      const cost = item.price * quantity;
      if (input.budgetTotal && spent + cost > input.budgetTotal) continue;
      picked.push(item);
      spent += cost;
      if (picked.length === 5) break;
    }
    suggestions = linesFor(picked, () => (perPlate ? `Fits about ₹${perPlate} a plate` : "Lower-cost dish on the menu"));
  } else if (text.includes("complete")) {
    const chosen = input.menu.filter((item) => selected.has(item.id));
    const have = new Set(chosen.map((item) => item.category_name));
    const wanted = ["Starters", "Main Course", "Rice & Biryani", "Breads", "Desserts", "Beverages"];
    const missing = wanted.filter((name) => !have.has(name));
    const anchor = chosen[chosen.length - 1];
    const pool = anchor ? suggestComplements(anchor, open, selected, input.bookings, 8) : open;
    const picked = missing
      .map((category) => pool.find((item) => item.category_name === category) ?? open.find((item) => item.category_name === category))
      .filter((item): item is MenuItem => Boolean(item));
    suggestions = linesFor(picked, (item) => `Fills the ${item.category_name.toLowerCase()} gap`);
    if (input.guestCount < 1) followUp = "How many guests is the event for?";
  } else {
    const words = text.split(/\s+/).filter((word) => word.length > 2);
    const matched = open.filter((item) => words.some((word) => item.name.toLowerCase().includes(word) || item.category_name.toLowerCase().includes(word)));
    suggestions = linesFor(matched, () => "Matches what you asked for");
  }

  if (suggestions.length === 0 && !followUp) {
    suggestions = linesFor(open.slice(0, 5), () => "On the menu now");
  }

  return { reply: replyFrom(suggestions), suggestions, followUp };
}
