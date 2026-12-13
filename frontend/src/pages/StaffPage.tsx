import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, formatTime, longDate, rupees, STATUS_LABEL } from "../api";
import type { Booking, BookingStatus } from "../types";
import { ErrorNote, Field } from "../ui";

const NEXT: Partial<Record<BookingStatus, { status: BookingStatus; label: string }>> = {
  pending: { status: "confirmed", label: "Confirm" },
  confirmed: { status: "preparing", label: "Start preparing" },
  preparing: { status: "dispatched", label: "Mark dispatched" },
  dispatched: { status: "completed", label: "Mark completed" },
};

const FILTERS = ["", "pending", "confirmed", "preparing", "dispatched", "completed", "cancelled"];

export default function StaffPage() {
  const queryClient = useQueryClient();
  const [date, setDate] = useState("");
  const [status, setStatus] = useState("");
  const bookings = useQuery({
    queryKey: ["staff-bookings", date, status],
    queryFn: () => {
      const params = new URLSearchParams();
      if (date) params.set("date", date);
      if (status) params.set("status", status);
      const query = params.toString();
      return api<Booking[]>(`/api/staff/bookings${query ? `?${query}` : ""}`);
    },
  });
  const update = useMutation({
    mutationFn: ({ id, next }: { id: number; next: BookingStatus }) =>
      api<Booking>(`/api/staff/bookings/${id}/status`, {
        method: "POST",
        body: JSON.stringify({ status: next }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["staff-bookings"] });
    },
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-display text-4xl">Kitchen bookings</h1>
        <p className="mt-1 text-sm text-ink/70">Move an event one step at a time, or cancel it before it is completed.</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:max-w-xl">
        <Field label="Date">
          <input className="input" type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        </Field>
        <Field label="Status">
          <select className="input" value={status} onChange={(event) => setStatus(event.target.value)}>
            {FILTERS.map((value) => (
              <option key={value || "all"} value={value}>
                {value ? STATUS_LABEL[value] : "All"}
              </option>
            ))}
          </select>
        </Field>
      </div>
      {bookings.isError ? <ErrorNote>Bookings could not be loaded.</ErrorNote> : null}
      {bookings.data && bookings.data.length === 0 ? <p className="text-sm text-ink/70">No bookings for that filter.</p> : null}
      <div className="space-y-4">
        {(bookings.data ?? []).map((booking) => {
          const next = NEXT[booking.status];
          return (
            <article key={booking.id} className="ticket p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs uppercase tracking-wide text-ink/55">
                    {booking.code} · {booking.customer_name} · {booking.customer_phone}
                  </p>
                  <h2 className="font-display text-3xl">
                    {booking.event_type} · {longDate(booking.event_date)}
                  </h2>
                  <p className="mt-1 text-sm text-ink/75">
                    {booking.meal_slot.name} {formatTime(booking.meal_slot.start_time)} · {booking.guest_count} guests · {booking.service_style}
                  </p>
                  <p className="mt-1 text-sm">{booking.venue_address}</p>
                  <p className="text-sm text-ink/70">On-site phone {booking.contact_phone}</p>
                </div>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold status-${booking.status}`}>
                  {STATUS_LABEL[booking.status]}
                </span>
              </div>
              <ul className="mt-3 space-y-1 text-sm">
                {booking.items.map((item) => (
                  <li key={item.id}>
                    {item.item_name} × {item.quantity} {item.unit}
                  </li>
                ))}
              </ul>
              {booking.notes ? <p className="mt-2 text-sm text-ink/70">{booking.notes}</p> : null}
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <p className="font-semibold">{rupees(booking.total)}</p>
                <div className="flex flex-wrap gap-2">
                  {next ? (
                    <button
                      type="button"
                      className="btn px-4 py-2"
                      disabled={update.isPending}
                      onClick={() => update.mutate({ id: booking.id, next: next.status })}
                    >
                      {next.label}
                    </button>
                  ) : null}
                  {booking.status !== "completed" && booking.status !== "cancelled" ? (
                    <button
                      type="button"
                      className="btn-ghost"
                      disabled={update.isPending}
                      onClick={() => update.mutate({ id: booking.id, next: "cancelled" })}
                    >
                      Cancel
                    </button>
                  ) : null}
                </div>
              </div>
              {update.isError && update.variables?.id === booking.id ? (
                <div className="mt-3">
                  <ErrorNote>{update.error instanceof Error ? update.error.message : "Could not update the booking."}</ErrorNote>
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
    </div>
  );
}
