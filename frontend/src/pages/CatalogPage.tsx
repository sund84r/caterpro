import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { DIETARY_LABEL, api, unitPrice } from "../api";
import { readCache, writeCache } from "../menuCache";
import { applyMenuPalette, paletteForBrowse } from "../palette";
import { filterDishes } from "../quote";
import type { Category, Dietary, MenuItem } from "../types";
import { DietaryMark } from "../ui";

function readDietary(value: string | null): "" | Dietary {
  if (value === "veg" || value === "non_veg" || value === "vegan") return value;
  return "";
}

const FILTERS: { id: "" | Dietary; label: string }[] = [
  { id: "", label: "All" },
  { id: "veg", label: "Veg" },
  { id: "non_veg", label: "Non-veg" },
  { id: "vegan", label: "Vegan" },
];

const PAGE = 9;

const MenuCard = memo(function MenuCard({ item }: { item: MenuItem }) {
  return (
    <article className={`menu-card ticket diet-${item.dietary} flex flex-col p-4`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-ink/50">{item.category_name}</p>
          <h2 className="mt-1 flex items-center gap-2 font-display text-lg font-semibold">
            <DietaryMark dietary={item.dietary} />
            {item.name}
          </h2>
        </div>
        {item.photo_url ? (
          <img src={item.photo_url} alt="" className="h-14 w-14 rounded-lg object-cover" loading="lazy" />
        ) : (
          <div className="flex h-14 w-14 items-center justify-center rounded-lg bg-burgundy/10 font-display text-lg font-semibold text-burgundy">
            {item.name.slice(0, 1)}
          </div>
        )}
      </div>
      <p className="mt-3 flex-1 text-sm leading-6 text-ink/75">{item.description}</p>
      <p className="mt-3 text-sm font-semibold">{unitPrice(item.price, item.unit)}</p>
      <p className="mt-1 text-xs text-ink/60">
        {DIETARY_LABEL[item.dietary]} · min {item.min_quantity} {item.unit}
        {item.min_quantity === 1 ? "" : "s"} · {item.min_guests} guests
      </p>
    </article>
  );
});

export default function CatalogPage() {
  const cached = readCache();
  const [params, setParams] = useSearchParams();
  const dietary = readDietary(params.get("dietary"));
  const [categoryId, setCategoryId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [shown, setShown] = useState(PAGE);
  const sentinel = useRef<HTMLDivElement>(null);

  function chooseDietary(next: "" | Dietary) {
    const nextParams = new URLSearchParams(params);
    if (next) nextParams.set("dietary", next);
    else nextParams.delete("dietary");
    setParams(nextParams, { replace: true });
  }

  useEffect(() => {
    const timer = window.setTimeout(() => setQ(search.trim()), 200);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    setShown(PAGE);
  }, [dietary, categoryId, q]);

  const categories = useQuery({
    queryKey: ["categories"],
    queryFn: async () => {
      const data = await api<Category[]>("/api/catalog/categories");
      writeCache({ categories: data });
      return data;
    },
    placeholderData: cached.categories,
    staleTime: 60_000,
  });
  const items = useQuery({
    queryKey: ["items", "all"],
    queryFn: async () => {
      const data = await api<MenuItem[]>("/api/catalog/items");
      writeCache({ items: data });
      return data;
    },
    placeholderData: cached.items,
    staleTime: 60_000,
  });

  const matched = useMemo(
    () => filterDishes(items.data ?? [], { dietary, query: q, categoryId }),
    [items.data, dietary, q, categoryId],
  );
  const visible = matched.slice(0, shown);

  useEffect(() => {
    applyMenuPalette(paletteForBrowse(dietary, matched));
  }, [dietary, matched]);

  useEffect(() => () => applyMenuPalette("blue"), []);

  useEffect(() => {
    const node = sentinel.current;
    if (!node || shown >= matched.length) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) setShown((count) => count + PAGE);
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, [shown, matched.length]);

  const waiting = items.isLoading && !items.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-burgundy">Menu</p>
          <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight">Dishes for the event</h1>
          <p className="mt-1 text-sm text-ink/70">Prices are per plate, tray, or piece. Minimums are for one event.</p>
        </div>
        <Link to="/book" className="btn">
          Book with this menu
        </Link>
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
        <label className="relative min-w-0 flex-1">
          <span className="sr-only">Search dishes</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink/50" aria-hidden="true" />
          <input
            className="input pl-9"
            value={search}
            placeholder="Search biryani, chaat, chai…"
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <div className="flex flex-wrap gap-2">
          {FILTERS.map((filter) => (
            <button
              key={filter.label}
              type="button"
              className={`chip ${dietary === filter.id ? "chip-on" : ""}`}
              onClick={() => chooseDietary(filter.id)}
            >
              {filter.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex gap-2 overflow-x-auto pb-1">
        <button type="button" className={`chip shrink-0 ${categoryId === null ? "chip-on" : ""}`} onClick={() => setCategoryId(null)}>
          All
        </button>
        {(categories.data ?? []).map((category) => (
          <button
            key={category.id}
            type="button"
            className={`chip shrink-0 ${categoryId === category.id ? "chip-on" : ""}`}
            onClick={() => setCategoryId(category.id)}
          >
            {category.name}
          </button>
        ))}
      </div>

      {items.isError ? <p className="text-sm text-burgundy">The menu could not be loaded.</p> : null}
      {!waiting && items.data && matched.length === 0 ? <p className="text-sm text-ink/70">No dishes match that filter.</p> : null}

      {waiting ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-hidden="true">
          {Array.from({ length: 6 }, (_, index) => (
            <div key={index} className="skeleton h-40" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {visible.map((item) => (
            <MenuCard key={item.id} item={item} />
          ))}
        </div>
      )}
      <div ref={sentinel} className="h-1" />
    </div>
  );
}
