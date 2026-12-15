import { describe, expect, it } from "vitest";
import { paletteForBrowse } from "./palette";

describe("paletteForBrowse", () => {
  it("uses green for vegetarian and vegan browsing", () => {
    expect(paletteForBrowse("veg", undefined)).toBe("green");
    expect(paletteForBrowse("vegan", [{ dietary: "non_veg" }])).toBe("green");
  });

  it("uses red for non-vegetarian browsing", () => {
    expect(paletteForBrowse("non_veg", undefined)).toBe("red");
  });

  it("follows a category when every visible dish shares one diet", () => {
    expect(paletteForBrowse("", [{ dietary: "veg" }, { dietary: "vegan" }])).toBe("green");
    expect(paletteForBrowse("", [{ dietary: "non_veg" }])).toBe("red");
    expect(paletteForBrowse("", [{ dietary: "veg" }, { dietary: "non_veg" }])).toBe("blue");
    expect(paletteForBrowse("", [])).toBe("blue");
  });
});
