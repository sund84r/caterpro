import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageCircle, Minus, Plus } from "lucide-react";
import { memo, useCallback, useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { api, formatTime, rupees, unitPrice } from "../api";
import { AssistantSheet } from "../AssistantSheet";
import { readCache, saveTemplate, writeCache } from "../menuCache";
import { filterDishes, quoteTotal } from "../quote";
import { suggestComplements } from "../suggestions";
import type { Booking, MenuItem, MealSlot, ShopMeta } from "../types";
import { DietaryMark, ErrorNote, Field } from "../ui";

const schema = z.object({
  event_type: z.string().min(1),
  event_date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Choose a date."),
  meal_slot_id: z.number().int().positive("Choose a meal."),
  guest_count: z.number({ invalid_type_error: "Enter the guest count." }).int().min(1, "Enter the guest count.").max(5000),
  service_style: z.string().min(1),
  venue_address: z.string().trim().min(8, "Enter the venue address.").max(240),
  contact_phone: z.string().regex(/^\d{10}$/, "Enter a 10-digit mobile number."),
  notes: z.string().max(500).optional(),
});

type FormValues = z.infer<typeof schema>;

const DishRow = memo(function DishRow({
  item,
  quantity,
  onChange,
}: {
  item: MenuItem;
  quantity: number;
  onChange: (id: number, quantity: number) => void;
}) {
  return (
    <div className="dish-row ticket flex flex-wrap items-center gap-3 p-3">
      <div className="min-w-0 flex-1">
        <p className="flex items-center gap-2 font-medium">
          <DietaryMark dietary={item.dietary} />
          {item.name}
        </p>
        <p className="text-xs text-ink/60">
          {unitPrice(item.price, item.unit)} · min {item.min_quantity} · {item.min_guests} guests
        </p>
      </div>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn-ghost px-2 py-2"
          aria-label={`Decrease ${item.name}`}
          onClick={() => onChange(item.id, quantity <= item.min_quantity ? 0 : quantity - 1)}
        >
          <Minus className="h-4 w-4" />
        </button>
        <input
          className="input w-16 px-1 text-center"
          type="number"
          min={0}
          aria-label={`${item.name} quantity`}
          value={quantity}
          onChange={(event) => onChange(item.id, Math.max(0, Number(event.target.value) || 0))}
        />
        <button
          type="button"
          className="btn-ghost px-2 py-2"
          aria-label={`Increase ${item.name}`}
          onClick={() => onChange(item.id, quantity === 0 ? item.min_quantity : quantity + 1)}
        >
          <Plus className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
});

export default function BookPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const cached = readCache();
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [formError, setFormError] = useState("");
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [budgetText, setBudgetText] = useState("");
  const [lastAdded, setLastAdded] = useState<number | null>(null);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [templateName, setTemplateName] = useState("House favourite");
  const meta = useQuery({ queryKey: ["meta"], queryFn: () => api<ShopMeta>("/api/meta") });
  const menu = useQuery({
    queryKey: ["items", "all"],
    queryFn: async () => {
      const data = await api<MenuItem[]>("/api/catalog/items");
      writeCache({ items: data });
      return data;
    },
    placeholderData: cached.items,
    staleTime: 60_000,
  });
  const pastOrders = useQuery({
    queryKey: ["bookings"],
    queryFn: async () => {
      const data = await api<Booking[]>("/api/bookings");
      writeCache({ bookings: data });
      return data;
    },
    placeholderData: cached.bookings,
    staleTime: 60_000,
  });
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      event_type: "Wedding",
      event_date: "",
      meal_slot_id: 0,
      guest_count: 25,
      service_style: "Buffet",
      venue_address: "",
      contact_phone: "",
      notes: "",
    },
  });
  const eventDate = form.watch("event_date");
  const guestCount = form.watch("guest_count");
  const slotId = form.watch("meal_slot_id");
  const budgetTotal = budgetText.trim() ? Math.max(0, Math.round(Number(budgetText))) : null;

  useEffect(() => {
    const timer = window.setTimeout(() => setQ(search.trim()), 200);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    if (meta.data && !form.getValues("event_date")) {
      form.setValue("event_date", meta.data.suggested_date);
    }
  }, [meta.data, form]);

  const slots = useQuery({
    queryKey: ["slots", eventDate],
    enabled: /^\d{4}-\d{2}-\d{2}$/.test(eventDate),
    queryFn: () => api<MealSlot[]>(`/api/slots?date=${eventDate}`),
  });

  useEffect(() => {
    if (!slots.data) return;
    if (!slots.data.some((slot) => slot.id === slotId && slot.availability === "open")) {
      const open = slots.data.find((slot) => slot.availability === "open");
      form.setValue("meal_slot_id", open?.id ?? 0);
    }
  }, [slots.data, slotId, form]);

  const quoteLines = useMemo(() => {
    return (menu.data ?? [])
      .map((item) => ({ item, quantity: quantities[item.id] ?? 0 }))
      .filter((line) => line.quantity > 0);
  }, [menu.data, quantities]);
  const quote = quoteTotal(quoteLines.map((line) => ({ price: line.item.price, quantity: line.quantity })));
  const filteredMenu = useMemo(() => filterDishes(menu.data ?? [], { query: q }), [menu.data, q]);
  const grouped = useMemo(() => {
    const map = new Map<string, MenuItem[]>();
    for (const item of filteredMenu) {
      const rows = map.get(item.category_name) ?? [];
      rows.push(item);
      map.set(item.category_name, rows);
    }
    return [...map.entries()];
  }, [filteredMenu]);
  const selectedIds = useMemo(
    () => new Set(Object.entries(quantities).filter((entry) => entry[1] > 0).map(([id]) => Number(id))),
    [quantities],
  );
  const anchor = menu.data?.find((item) => item.id === lastAdded) ?? null;
  const complements = anchor ? suggestComplements(anchor, menu.data ?? [], selectedIds, pastOrders.data ?? []) : [];

  const setQty = useCallback((id: number, quantity: number) => {
    setQuantities((current) => {
      if ((current[id] ?? 0) === 0 && quantity > 0) setLastAdded(id);
      const next = { ...current };
      if (quantity <= 0) delete next[id];
      else next[id] = quantity;
      return next;
    });
  }, []);

  return (
    <>
    <form
      className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]"
      onSubmit={form.handleSubmit(async (values) => {
        setFormError("");
        if (quoteLines.length === 0) {
          setFormError("Choose at least one dish.");
          return;
        }
        for (const line of quoteLines) {
          if (line.quantity < line.item.min_quantity) {
            setFormError(`${line.item.name} needs at least ${line.item.min_quantity} ${line.item.unit}.`);
            return;
          }
          if (values.guest_count < line.item.min_guests) {
            setFormError(`${line.item.name} needs at least ${line.item.min_guests} guests.`);
            return;
          }
        }
        try {
          await api<Booking>("/api/bookings", {
            method: "POST",
            body: JSON.stringify({
              ...values,
              notes: values.notes ?? "",
              items: quoteLines.map((line) => ({ menu_item_id: line.item.id, quantity: line.quantity })),
            }),
          });
          await queryClient.invalidateQueries({ queryKey: ["bookings"] });
          navigate("/bookings");
        } catch (caught) {
          setFormError(caught instanceof Error ? caught.message : "The booking was not saved.");
        }
      })}
    >
      <div className="space-y-5">
        <div>
          <h1 className="font-display text-4xl">Book an event</h1>
          <p className="mt-1 text-sm text-ink/70">The quote updates as you add dishes. The kitchen confirms the booking.</p>
        </div>

        <section className="ticket space-y-4 p-5">
          <h2 className="font-display text-2xl">The gathering</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Event" error={form.formState.errors.event_type?.message}>
              <select className="input" {...form.register("event_type")}>
                {(meta.data?.event_types ?? ["Wedding", "Corporate", "Birthday", "House Party", "Festival"]).map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </Field>
            <Field label="Date" error={form.formState.errors.event_date?.message}>
              <input className="input" type="date" min={meta.data?.today} {...form.register("event_date")} />
            </Field>
            <Field label="Guests" error={form.formState.errors.guest_count?.message}>
              <input className="input" type="number" min={1} {...form.register("guest_count", { valueAsNumber: true })} />
            </Field>
            <Field label="Budget, total ₹">
              <input className="input" inputMode="numeric" value={budgetText} placeholder="Optional" onChange={(event) => setBudgetText(event.target.value.replace(/[^\d]/g, ""))} />
            </Field>
            <Field label="Service" error={form.formState.errors.service_style?.message}>
              <select className="input" {...form.register("service_style")}>
                {(meta.data?.service_styles ?? ["Buffet", "Plated", "Drop-off Boxes"]).map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </Field>
            <Field label="Venue address" error={form.formState.errors.venue_address?.message}>
              <input className="input" {...form.register("venue_address")} />
            </Field>
            <Field label="Contact phone" error={form.formState.errors.contact_phone?.message}>
              <input className="input" inputMode="numeric" {...form.register("contact_phone")} />
            </Field>
          </div>
          <Field label="Dietary or setup notes" error={form.formState.errors.notes?.message}>
            <textarea className="input min-h-24" {...form.register("notes")} />
          </Field>
        </section>

        <section className="space-y-3">
          <h2 className="font-display text-2xl">Meal slot</h2>
          {form.formState.errors.meal_slot_id ? <p className="text-xs text-burgundy">{form.formState.errors.meal_slot_id.message}</p> : null}
          <div className="grid gap-3 sm:grid-cols-2">
            {(slots.data ?? []).map((slot) => {
              const open = slot.availability === "open";
              const selected = slotId === slot.id;
              return (
                <button
                  key={slot.id}
                  type="button"
                  disabled={!open}
                  className={`ticket p-4 text-left disabled:opacity-60 ${selected && open ? "ring-2 ring-burgundy" : ""}`}
                  onClick={() => form.setValue("meal_slot_id", slot.id, { shouldValidate: true })}
                >
                  <p className="font-display text-2xl">{slot.name}</p>
                  <p className="text-sm text-ink/70">
                    {formatTime(slot.start_time)} – {formatTime(slot.end_time)}
                  </p>
                  <p className="mt-2 text-sm font-medium">
                    {slot.availability === "open" && `${slot.remaining} of ${slot.capacity} events open`}
                    {slot.availability === "full" && "Full"}
                    {slot.availability === "closed" && "Closed"}
                  </p>
                </button>
              );
            })}
          </div>
        </section>

        <section className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-display text-2xl">Dishes</h2>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                if (!Number.isFinite(guestCount)) return;
                setQuantities((current) => {
                  const next = { ...current };
                  for (const item of menu.data ?? []) {
                    if ((item.unit === "plate" || item.unit === "piece") && (next[item.id] ?? 0) > 0) {
                      next[item.id] = Math.max(item.min_quantity, guestCount);
                    }
                  }
                  return next;
                });
              }}
            >
              Match plates to guests
            </button>
          </div>
          <input className="input" value={search} placeholder="Filter the menu" onChange={(event) => setSearch(event.target.value)} />
          {menu.isLoading && !menu.data ? (
            <div className="space-y-2" aria-hidden="true">
              {Array.from({ length: 4 }, (_, index) => (
                <div key={index} className="skeleton h-16" />
              ))}
            </div>
          ) : null}
          {anchor && complements.length > 0 ? (
            <div className="ticket space-y-2 p-3">
              <p className="text-sm font-medium">Goes with {anchor.name}</p>
              <div className="flex gap-2 overflow-x-auto">
                {complements.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className="chip shrink-0"
                    onClick={() => setQty(item.id, item.min_quantity)}
                  >
                    + Add {item.name}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
          <div className="flex flex-wrap items-center gap-2">
            <input className="input w-48" value={templateName} aria-label="Template name" onChange={(event) => setTemplateName(event.target.value)} />
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                const lines = [...selectedIds].map((id) => ({ id, quantity: quantities[id] ?? 0 })).filter((line) => line.quantity > 0);
                if (lines.length === 0 || !templateName.trim()) return;
                saveTemplate({ name: templateName.trim(), lines });
              }}
            >
              Save template
            </button>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                const latest = (pastOrders.data ?? []).find((booking) => booking.status !== "cancelled");
                if (!latest || !menu.data) return;
                const next: Record<number, number> = {};
                for (const line of latest.items) {
                  const item = menu.data.find((dish) => dish.id === line.menu_item_id || dish.name === line.item_name);
                  if (item) next[item.id] = line.quantity;
                }
                setQuantities(next);
              }}
            >
              Use latest order
            </button>
          </div>
          {grouped.map(([category, rows]) => (
            <div key={category}>
              <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-ink/60">{category}</h3>
              <div className="space-y-2">
                {rows.map((item) => (
                  <DishRow key={item.id} item={item} quantity={quantities[item.id] ?? 0} onChange={setQty} />
                ))}
              </div>
            </div>
          ))}
        </section>
      </div>

      <aside className="lg:sticky lg:top-4 lg:self-start">
        <div className="ticket space-y-3 p-5">
          <h2 className="font-display text-2xl">Estimate</h2>
          {quoteLines.length === 0 ? <p className="text-sm text-ink/70">Add a dish to see the quote.</p> : null}
          <ul className="space-y-2 text-sm">
            {quoteLines.map((line) => (
              <li key={line.item.id} className="flex flex-col gap-0.5">
                <span className="font-medium">{line.item.name}</span>
                <span className="text-ink/70">
                  {rupees(line.item.price)} × {line.quantity} = {rupees(line.item.price * line.quantity)}
                </span>
              </li>
            ))}
          </ul>
          <div className="flex justify-between border-t border-line pt-3 font-semibold">
            <span>Total</span>
            <span>{rupees(quote)}</span>
          </div>
          <p className="text-xs leading-5 text-ink/60">Subtotal and total use the current menu price. A later price change does not rewrite this booking.</p>
          <ErrorNote>{formError}</ErrorNote>
          <button className="btn w-full" type="submit" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting ? "Sending…" : "Request booking"}
          </button>
        </div>
      </aside>
    </form>
    <button
      type="button"
      className="btn fixed bottom-4 right-4 z-20 shadow-card"
      onClick={() => setAssistantOpen(true)}
    >
      <MessageCircle className="h-4 w-4" aria-hidden="true" />
      Assistant
    </button>
    <AssistantSheet
      open={assistantOpen}
      onClose={() => setAssistantOpen(false)}
      menu={menu.data ?? []}
      quantities={quantities}
      guestCount={guestCount}
      budgetTotal={budgetTotal}
      bookings={pastOrders.data ?? []}
      onAdd={(id) => {
        const item = menu.data?.find((dish) => dish.id === id);
        if (item) setQty(id, quantities[id] ? quantities[id] + 1 : item.min_quantity);
      }}
    />
    </>
  );
}
