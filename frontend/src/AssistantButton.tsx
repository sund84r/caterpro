import { useQuery } from "@tanstack/react-query";
import { MessageCircle } from "lucide-react";
import { useState } from "react";
import { useLocation } from "react-router-dom";
import { api } from "./api";
import { AssistantSheet } from "./AssistantSheet";
import { readCache, writeCache } from "./menuCache";
import { setOrderQuantity, useOrderDraft, useOrderMeta } from "./orderDraft";
import { useSession } from "./session";
import type { Booking, MenuItem } from "./types";

const PAGES = new Set(["/", "/catalog", "/book", "/bookings"]);

export function AssistantButton() {
  const location = useLocation();
  const session = useSession();
  const quantities = useOrderDraft();
  const { guestCount, budgetTotal } = useOrderMeta();
  const [open, setOpen] = useState(false);
  const cached = readCache();
  const customer = session?.role === "customer";
  const menu = useQuery({
    queryKey: ["items", "all"],
    queryFn: async () => {
      const data = await api<MenuItem[]>("/api/catalog/items");
      writeCache({ items: data });
      return data;
    },
    placeholderData: cached.items,
    staleTime: 60_000,
    enabled: PAGES.has(location.pathname),
  });
  const bookings = useQuery({
    queryKey: ["bookings"],
    queryFn: async () => {
      const data = await api<Booking[]>("/api/bookings");
      writeCache({ bookings: data });
      return data;
    },
    placeholderData: customer ? cached.bookings : [],
    staleTime: 60_000,
    enabled: PAGES.has(location.pathname) && customer,
  });

  if (!PAGES.has(location.pathname)) return null;

  return (
    <>
      <button type="button" className="btn fixed bottom-4 right-4 z-20 shadow-card" onClick={() => setOpen(true)}>
        <MessageCircle className="h-4 w-4" aria-hidden="true" />
        Assistant
      </button>
      <AssistantSheet
        open={open}
        onClose={() => setOpen(false)}
        menu={menu.data ?? []}
        quantities={quantities}
        guestCount={guestCount}
        budgetTotal={budgetTotal}
        bookings={bookings.data ?? []}
        onAdd={(id) => {
          const item = menu.data?.find((dish) => dish.id === id);
          if (!item) return;
          setOrderQuantity(id, quantities[id] ? quantities[id] + 1 : item.min_quantity);
        }}
      />
    </>
  );
}
