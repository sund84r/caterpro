import { useSyncExternalStore } from "react";

const KEY = "caterpro.order-draft";

type OrderMeta = {
  guestCount: number;
  budgetTotal: number | null;
};

function readDraft(): Record<number, number> {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, number>;
    const next: Record<number, number> = {};
    for (const [id, quantity] of Object.entries(parsed)) {
      const numeric = Number(id);
      if (Number.isInteger(numeric) && numeric > 0 && typeof quantity === "number" && quantity > 0) next[numeric] = quantity;
    }
    return next;
  } catch {
    return {};
  }
}

let quantities = readDraft();
let meta: OrderMeta = { guestCount: 25, budgetTotal: null };
const listeners = new Set<() => void>();

function emit() {
  try {
    localStorage.setItem(KEY, JSON.stringify(quantities));
  } catch {
    /* private mode or a full disk */
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useOrderDraft() {
  return useSyncExternalStore(subscribe, () => quantities, () => quantities);
}

export function useOrderMeta() {
  return useSyncExternalStore(subscribe, () => meta, () => meta);
}

export function setOrderQuantity(id: number, quantity: number) {
  const next = { ...quantities };
  if (quantity <= 0) delete next[id];
  else next[id] = quantity;
  quantities = next;
  emit();
}

export function replaceOrderDraft(next: Record<number, number>) {
  quantities = next;
  emit();
}

export function setOrderMeta(guestCount: number, budgetTotal: number | null) {
  const guests = Number.isFinite(guestCount) && guestCount > 0 ? guestCount : 25;
  if (meta.guestCount === guests && meta.budgetTotal === budgetTotal) return;
  meta = { guestCount: guests, budgetTotal };
  listeners.forEach((listener) => listener());
}
