import { describe, expect, it } from "vitest";
import { filterDishes, quoteTotal } from "./quote";

const dishes = [
  { id: 1, name: "Veg Dum Biryani", description: "Layered rice", dietary: "veg", category_id: 3, price: 210 },
  { id: 2, name: "Hyderabadi Chicken Biryani", description: "Dum chicken", dietary: "non_veg", category_id: 3, price: 280 },
  { id: 3, name: "Dal Makhani", description: "Slow-cooked lentils", dietary: "veg", category_id: 2, price: 950 },
];

describe("quoteTotal", () => {
  it("adds whole-rupee line amounts", () => {
    expect(quoteTotal([{ price: 950, quantity: 1 }, { price: 180, quantity: 10 }])).toBe(2750);
    expect(quoteTotal([])).toBe(0);
  });
});

describe("filterDishes", () => {
  it("filters by search, dietary mark, and category", () => {
    expect(filterDishes(dishes, { query: "biryani" }).map((item) => item.name)).toEqual([
      "Veg Dum Biryani",
      "Hyderabadi Chicken Biryani",
    ]);
    expect(filterDishes(dishes, { query: "biryani", dietary: "veg" }).map((item) => item.name)).toEqual([
      "Veg Dum Biryani",
    ]);
    expect(filterDishes(dishes, { categoryId: 2 }).map((item) => item.name)).toEqual(["Dal Makhani"]);
  });
});
