import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CalendarDays, ChefHat, ClipboardList } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { Category } from "../types";

const STEPS = [
  {
    icon: ClipboardList,
    title: "Choose the menu",
    text: "Starters through live counters, with veg, non-veg, and vegan marks and a price per plate or tray.",
  },
  {
    icon: CalendarDays,
    title: "Hold a meal slot",
    text: "Breakfast, lunch, high tea, or dinner. Each day has a fixed number of events the kitchen can take.",
  },
  {
    icon: ChefHat,
    title: "Follow the kitchen",
    text: "A booking moves from pending to confirmed, preparing, dispatched, and completed.",
  },
];

export default function HomePage() {
  const categories = useQuery({
    queryKey: ["categories"],
    queryFn: () => api<Category[]>("/api/catalog/categories"),
  });

  return (
    <div className="space-y-8">
      <section className="ticket overflow-hidden p-6 sm:p-10">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-burgundy">Catering for the table you are gathering</p>
        <h1 className="mt-3 max-w-2xl font-display text-4xl leading-tight sm:text-5xl">
          Weddings, offices, birthdays, and the Sunday lunch at home.
        </h1>
        <p className="mt-4 max-w-xl text-base leading-7 text-ink/80">
          Pick the event, the meal, and the dishes. CaterPro quotes the menu from today&apos;s prices and keeps a seat in that meal&apos;s capacity until the kitchen confirms it.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link to="/catalog" className="btn">
            Browse the menu
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
          <Link to="/book" className="btn-ghost">
            Book an event
          </Link>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {STEPS.map((step) => (
          <article key={step.title} className="ticket p-5">
            <step.icon className="h-5 w-5 text-burgundy" aria-hidden="true" />
            <h2 className="mt-3 font-display text-2xl">{step.title}</h2>
            <p className="mt-2 text-sm leading-6 text-ink/80">{step.text}</p>
          </article>
        ))}
      </section>

      <section>
        <div className="mb-3 flex items-end justify-between gap-3">
          <h2 className="font-display text-3xl">On the menu</h2>
          <Link to="/catalog" className="text-sm font-semibold text-burgundy">
            See every dish
          </Link>
        </div>
        {categories.isError ? <p className="text-sm text-burgundy">The menu could not be loaded.</p> : null}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {(categories.data ?? []).map((category) => (
            <Link key={category.id} to="/catalog" className="ticket block p-4 transition hover:-translate-y-0.5">
              <p className="text-xs uppercase tracking-wide text-ink/60">Category</p>
              <h3 className="mt-1 font-display text-2xl">{category.name}</h3>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
