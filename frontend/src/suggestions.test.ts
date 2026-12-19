import { describe, expect, it } from "vitest";
import { dietCompatible, suggestComplements } from "./suggestions";
import type { Booking, MenuItem } from "./types";

function item(partial: Partial<MenuItem> & Pick<MenuItem, "id" | "name" | "category_name" | "dietary">): MenuItem {
  return {
    category_id: 1,
    description: "",
    unit: "plate",
    price: 100,
    min_quantity: 1,
    min_guests: 1,
    photo_url: null,
    is_available: true,
    display_order: partial.id,
    ...partial,
  };
}

const menu: MenuItem[] = [
  item({ id: 1, name: "Butter Chicken", category_name: "Main Course", dietary: "non_veg", price: 1450, unit: "tray" }),
  item({ id: 2, name: "Butter Naan", category_name: "Breads", dietary: "veg", price: 30, unit: "piece" }),
  item({ id: 3, name: "Tandoori Roti", category_name: "Breads", dietary: "vegan", price: 20, unit: "piece" }),
  item({ id: 4, name: "Masala Chai", category_name: "Beverages", dietary: "veg", price: 30 }),
  item({ id: 5, name: "Chicken 65", category_name: "Starters", dietary: "non_veg" }),
];

const bookings = [
  {
    status: "completed",
    items: [{ item_name: "Butter Chicken" }, { item_name: "Butter Naan" }],
  },
] as Booking[];

describe("suggestComplements", () => {
  it("keeps a vegan plate vegan", () => {
    expect(dietCompatible("vegan", "veg")).toBe(false);
    expect(dietCompatible("veg", "non_veg")).toBe(false);
    expect(dietCompatible("non_veg", "veg")).toBe(true);
  });

  it("pairs a main with bread that was ordered beside it", () => {
    const anchor = menu[0];
    const picks = suggestComplements(anchor, menu, new Set([anchor.id]), bookings);
    expect(picks.map((row) => row.name)).toContain("Butter Naan");
    expect(picks.map((row) => row.name)).not.toContain("Chicken 65");
    expect(picks.length).toBeLessThanOrEqual(5);
  });
});
