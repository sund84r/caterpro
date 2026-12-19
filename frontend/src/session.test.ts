import { describe, expect, it } from "vitest";
import { homeFor, pathAllowed } from "./session";

describe("role homes and guards", () => {
  it("sends customers home and the kitchen to the dashboard", () => {
    expect(homeFor("customer")).toBe("/");
    expect(homeFor("staff")).toBe("/staff");
    expect(homeFor("admin")).toBe("/staff");
    expect(homeFor("superadmin")).toBe("/staff");
  });

  it("keeps each role on the routes that belong to them", () => {
    expect(pathAllowed("customer", "/book")).toBe(true);
    expect(pathAllowed("customer", "/book#dishes")).toBe(true);
    expect(pathAllowed("customer", "/staff")).toBe(false);
    expect(pathAllowed("customer", "/login")).toBe(false);
    expect(pathAllowed("staff", "/staff/catalog")).toBe(true);
    expect(pathAllowed("staff", "/bookings")).toBe(false);
    expect(pathAllowed("admin", "//staff")).toBe(false);
  });
});
