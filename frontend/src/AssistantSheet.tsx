import { Minus, Plus, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, rupees } from "./api";
import { repeatedNames, trendingNames } from "./menuCache";
import { planMenu, type PlanDish } from "./planner";
import type { Booking, MenuItem } from "./types";

const CHIPS = ["Suggest from budget", "Use a past order", "Show trending menu", "Complete my current menu"] as const;

type ChatMessage = {
  role: "user" | "assistant";
  text: string;
  suggestions: PlanDish[];
  followUp?: string;
};

type AssistantResponse = {
  reply: string;
  follow_up: string;
  suggestions: { name: string; category: string; price: number; unit: string; reason: string }[];
};

type AssistantSheetProps = {
  open: boolean;
  onClose: () => void;
  menu: MenuItem[];
  quantities: Record<number, number>;
  guestCount: number;
  budgetTotal: number | null;
  bookings: Booking[];
  onChange: (id: number, quantity: number) => void;
};

export function AssistantSheet({ open, onClose, menu, quantities, guestCount, budgetTotal, bookings, onChange }: AssistantSheetProps) {
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [pickedIds, setPickedIds] = useState<number[]>([]);
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const showBookMenu = pickedIds.some((id) => (quantities[id] ?? 0) > 0);

  useEffect(() => {
    if (!open) setPickedIds([]);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const node = listRef.current;
    if (!node) return;
    node.scrollTop = node.scrollHeight;
  }, [open, messages, sending]);

  if (!open) return null;

  function goToBook() {
    onClose();
    if (window.location.pathname === "/book") {
      document.getElementById("book-dishes")?.scrollIntoView({ block: "start" });
      return;
    }
    navigate("/book#dishes");
  }

  function step(id: number, direction: 1 | -1) {
    const item = menu.find((dish) => dish.id === id);
    const minimum = item?.min_quantity ?? 1;
    const current = quantities[id] ?? 0;
    const next = direction > 0 ? (current === 0 ? minimum : current + 1) : current <= minimum ? 0 : current - 1;
    if (direction > 0) setPickedIds((currentIds) => (currentIds.includes(id) ? currentIds : [...currentIds, id]));
    onChange(id, next);
  }

  const selectedIds = Object.entries(quantities)
    .filter((entry) => entry[1] > 0)
    .map(([id]) => Number(id));

  async function ask(message?: string) {
    const text = (message ?? inputRef.current?.value ?? draft).trim();
    if (!text || sending) return;
    const local = planMenu({ message: text, menu, selectedIds, guestCount, budgetTotal, bookings });
    setMessages((current) => [
      ...current,
      { role: "user", text, suggestions: [] },
      { role: "assistant", text: local.reply || "I could not build a menu from that.", suggestions: local.suggestions, followUp: local.followUp },
    ]);
    setDraft("");
    if (inputRef.current) inputRef.current.value = "";
    setSending(true);
    try {
      const remote = await api<AssistantResponse>("/api/assistant/chat", {
        method: "POST",
        body: JSON.stringify({
          message: text,
          guest_count: Number.isFinite(guestCount) ? guestCount : 0,
          budget_total: budgetTotal,
          selected_ids: selectedIds,
          recent_orders: bookings.filter((booking) => booking.status !== "cancelled").slice(0, 3).flatMap((booking) => booking.items.map((item) => item.item_name)),
          repeated: repeatedNames(bookings),
          trending: trendingNames(bookings),
        }),
      });
      const suggestions: PlanDish[] = [];
      for (const row of remote.suggestions) {
        const item = menu.find((dish) => dish.name.toLowerCase() === row.name.toLowerCase());
        if (!item) continue;
        suggestions.push({ id: item.id, name: item.name, category: item.category_name, price: item.price, unit: item.unit, reason: row.reason });
      }
      if (remote.reply || suggestions.length > 0) {
        setMessages((current) => {
          const next = [...current];
          const last = next[next.length - 1];
          if (last?.role === "assistant") {
            next[next.length - 1] = {
              role: "assistant",
              text: remote.reply || last.text,
              suggestions: suggestions.length > 0 ? suggestions : last.suggestions,
              followUp: remote.follow_up,
            };
          }
          return next;
        });
      }
    } catch (error) {
      const note = error instanceof Error && error.message ? error.message : "The assistant could not answer just now.";
      setMessages((current) => {
        const next = [...current];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !last.text.trim()) {
          next[next.length - 1] = { ...last, text: note };
        }
        return next;
      });
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="fixed inset-0 z-30 flex items-end justify-center sm:items-stretch sm:justify-end">
      <button type="button" className="absolute inset-0 bg-ink/40" aria-label="Close assistant" onClick={onClose} />
      <section className="relative z-10 flex max-h-[85vh] w-full flex-col bg-card shadow-card sm:h-full sm:max-h-none sm:w-[24rem] sm:border-l sm:border-line">
        <header className="flex items-center justify-between border-b border-line px-4 py-3">
          <div>
            <p className="font-display text-lg font-semibold">Menu assistant</p>
            <p className="text-xs text-ink/60">Uses this order, your bookings, and the live menu.</p>
          </div>
          <button type="button" className="btn-ghost px-2 py-2" aria-label="Close" onClick={onClose}>
            <X className="h-4 w-4" />
          </button>
        </header>
        <div className="flex gap-2 overflow-x-auto px-4 py-3">
          {CHIPS.map((chip) => (
            <button key={chip} type="button" className="chip shrink-0" onClick={() => void ask(chip)}>
              {chip}
            </button>
          ))}
        </div>
        <div ref={listRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 pb-3">
          {messages.length === 0 ? <p className="text-sm text-ink/70">Ask for a menu, or use a chip above.</p> : null}
          {messages.map((message, index) => (
            <article key={`${message.role}-${index}`} className={message.role === "user" ? "text-sm font-medium" : "ticket space-y-2 p-3 text-sm"}>
              {message.text.split("\n").map((line, lineIndex) => {
                const item = message.suggestions.find((row) => line.startsWith(row.name));
                const selected = item ? (quantities[item.id] ?? 0) > 0 : false;
                if (!item) {
                  return (
                    <p key={lineIndex} className="whitespace-pre-wrap leading-6">
                      {line}
                    </p>
                  );
                }
                return (
                  <p key={lineIndex} className={`rounded-md px-2 py-1 leading-6 ${selected ? "bg-burgundy/10 font-semibold text-burgundy" : ""}`}>
                    {line}
                  </p>
                );
              })}
              {message.suggestions.map((item) => {
                const quantity = quantities[item.id] ?? 0;
                const selected = quantity > 0;
                return (
                  <div
                    key={item.id}
                    className={`flex items-start justify-between gap-2 border-t pt-2 ${selected ? "rounded-lg border-burgundy bg-burgundy/10 px-2 pb-2" : "border-line"}`}
                  >
                    <div>
                      <p className="font-medium">{item.name}</p>
                      <p className="text-xs text-ink/60">
                        {item.category} · {rupees(item.price)} / {item.unit}
                      </p>
                      <p className="text-xs text-ink/70">{item.reason}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1">
                      <button type="button" className="btn-ghost px-2 py-2" aria-label={`Decrease ${item.name}`} onClick={() => step(item.id, -1)}>
                        <Minus className="h-4 w-4" />
                      </button>
                      <span className="w-8 text-center text-sm font-semibold tabular-nums" aria-live="polite">
                        {quantity}
                      </span>
                      <button type="button" className="btn-ghost px-2 py-2" aria-label={`Increase ${item.name}`} onClick={() => step(item.id, 1)}>
                        <Plus className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                );
              })}
              {message.followUp ? <p className="text-xs text-ink/70">{message.followUp}</p> : null}
            </article>
          ))}
        </div>
        <div className="flex shrink-0 gap-2 border-t border-line p-3">
          <label className="min-w-0 flex-1">
            <span className="sr-only">Message the assistant</span>
            <input
              ref={inputRef}
              className="input"
              value={draft}
              placeholder="Veg menu for 40, under ₹15,000"
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  void ask();
                }
              }}
            />
          </label>
          <button
            className="btn shrink-0"
            type="button"
            disabled={!showBookMenu && sending}
            onPointerDown={(event) => event.preventDefault()}
            onClick={() => {
              if (showBookMenu) goToBook();
              else void ask();
            }}
          >
            {showBookMenu ? "Book menu" : sending ? "Sending…" : "Send"}
          </button>
        </div>
      </section>
    </div>
  );
}
