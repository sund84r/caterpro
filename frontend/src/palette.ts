import type { Dietary } from "./types";

export type MenuPalette = "blue" | "green" | "red";

export function paletteForBrowse(dietary: "" | Dietary, items: { dietary: string }[] | undefined): MenuPalette {
  if (dietary === "non_veg") return "red";
  if (dietary === "veg" || dietary === "vegan") return "green";
  if (!items || items.length === 0) return "blue";
  const hasNonVeg = items.some((item) => item.dietary === "non_veg");
  const hasPlant = items.some((item) => item.dietary !== "non_veg");
  if (hasNonVeg && !hasPlant) return "red";
  if (hasPlant && !hasNonVeg) return "green";
  return "blue";
}

export function applyMenuPalette(palette: MenuPalette) {
  if (palette === "blue") delete document.documentElement.dataset.palette;
  else document.documentElement.dataset.palette = palette;
}
