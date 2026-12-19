export function quoteTotal(lines: { price: number; quantity: number }[]) {
  return lines.reduce((sum, line) => sum + line.price * line.quantity, 0);
}

export function filterDishes<T extends { name: string; description: string; dietary: string; category_id: number }>(
  items: T[],
  filter: { dietary?: string; query?: string; categoryId?: number | null },
) {
  const query = filter.query?.trim().toLowerCase() ?? "";
  return items.filter((item) => {
    if (filter.categoryId && item.category_id !== filter.categoryId) return false;
    if (filter.dietary && item.dietary !== filter.dietary) return false;
    if (!query) return true;
    return item.name.toLowerCase().includes(query) || item.description.toLowerCase().includes(query);
  });
}
