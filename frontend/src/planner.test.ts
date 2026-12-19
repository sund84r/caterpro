import { describe, expect, it } from "vitest";
import { planMenu } from "./planner";
import type { Booking, MenuItem } from "./types";

const menu = [
  { id: 1, category_id: 1, category_name: "Main Course", name: "Dal Makhani", description: "", dietary: "veg", unit: "tray", price: 950, min_quantity: 1, min_guests: 20, photo_url: null, is_available: true, display_order: 1 },
  { id: 2, category_id: 2, category_name: "Breads", name: "Butter Naan", description: "", dietary: "veg", unit: "piece", price: 30, min_quantity: 20, min_guests: 10, photo_url: null, is_available: true, display_order: 2 },
  { id: 3, category_id: 3, category_name: "Rice & Biryani", name: "Veg Dum Biryani", description: "", dietary: "veg", unit: "plate", price: 210, min_quantity: 15, min_guests: 15, photo_url: null, is_available: true, display_order: 3 },
] as MenuItem[];

const bookings = [
  {
    status: "completed",
    items: [
      { item_name: "Veg Dum Biryani", quantity: 20 },
      { item_name: "Butter Naan", quantity: 20 },
    ],
  },
  {
    status: "completed",
    items: [{ item_name: "Veg Dum Biryani", quantity: 20 }, { item_name: "Butter Naan", quantity: 40 }],
  },
] as Booking[];

describe("planMenu", () => {
  it("lists trending dishes with a price and a reason", () => {
    const plan = planMenu({ message: "Show trending menu", menu, selectedIds: [], guestCount: 30, budgetTotal: null, bookings });
    expect(plan.suggestions[0]?.name).toBe("Butter Naan");
    expect(plan.reply).toContain("₹30");
    expect(plan.suggestions[0]?.reason).toMatch(/demand/i);
  });

  it("asks for a budget when the chip has none", () => {
    const plan = planMenu({ message: "Suggest from budget", menu, selectedIds: [], guestCount: 20, budgetTotal: null, bookings });
    expect(plan.followUp).toMatch(/budget/i);
  });

  it("stays inside a total budget", () => {
    const plan = planMenu({ message: "Suggest from budget", menu, selectedIds: [], guestCount: 20, budgetTotal: 2000, bookings });
    const spend = plan.suggestions.reduce((sum, item) => sum + item.price * (item.unit === "tray" ? 1 : 20), 0);
    expect(spend).toBeLessThanOrEqual(2000);
    expect(plan.suggestions.some((item) => item.name === "Veg Dum Biryani")).toBe(false);
  });
});
