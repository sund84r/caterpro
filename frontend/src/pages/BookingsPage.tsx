import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, formatTime, longDate, rupees, STATUS_LABEL } from "../api";
import type { Booking, BookingStatus } from "../types";
import { ErrorNote } from "../ui";

const STEPS: BookingStatus[] = ["pending", "confirmed", "preparing", "dispatched", "completed"];

export default function BookingsPage() {
  const queryClient = useQueryClient();
  const bookings = useQuery({
    queryKey: ["bookings"],
    queryFn: () => api<Booking[]>("/api/bookings"),
  });
  const cancel = useMutation({
    mutationFn: (id: number) => api<Booking>(`/api/bookings/${id}/cancel`, { method: "POST" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["bookings"] });
    },
  });

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-4xl">Your bookings</h1>
        <p className="mt-1 text-sm text-ink/70">You can cancel a pending or confirmed booking before that meal starts.</p>
      </div>
      {bookings.isError ? <ErrorNote>Your bookings could not be loaded.</ErrorNote> : null}
      {bookings.data && bookings.data.length === 0 ? (
        <p className="ticket p-5 text-sm">No events yet. Book one from the menu.</p>
      ) : null}
      <div className="space-y-4">
        {(bookings.data ?? []).map((booking) => {
          const step = STEPS.indexOf(booking.status);
          return (
            <article key={booking.id} className="ticket p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs uppercase tracking-wide text-ink/55">{booking.code}</p>
                  <h2 className="font-display text-3xl">
                    {booking.event_type} · {longDate(booking.event_date)}
                  </h2>
                  <p className="mt-1 text-sm text-ink/75">
                    {booking.meal_slot.name}, {formatTime(booking.meal_slot.start_time)} – {formatTime(booking.meal_slot.end_time)} ·{" "}
                    {booking.guest_count} guests · {booking.service_style}
                  </p>
                </div>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold status-${booking.status}`}>
                  {STATUS_LABEL[booking.status]}
                </span>
              </div>
              {booking.status === "cancelled" ? (
                <p className="mt-4 text-sm">This booking was cancelled.</p>
              ) : (
                <ol className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-5">
                  {STEPS.map((status, index) => (
                    <li
                      key={status}
                      className={`rounded-2xl px-2 py-2 text-center text-xs font-semibold ${index <= step ? "bg-burgundy text-white" : "bg-ink/5"}`}
                    >
                      {STATUS_LABEL[status]}
                    </li>
                  ))}
                </ol>
              )}
              <p className="mt-4 text-sm">{booking.venue_address}</p>
              <ul className="mt-3 space-y-1 text-sm">
                {booking.items.map((item) => (
                  <li key={item.id} className="flex justify-between gap-3">
                    <span>
                      {item.item_name} × {item.quantity} {item.unit}
                    </span>
                    <span>{rupees(item.line_total)}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-right font-semibold">Total {rupees(booking.total)}</p>
              {booking.notes ? <p className="mt-2 text-sm text-ink/70">{booking.notes}</p> : null}
              {booking.status === "pending" || booking.status === "confirmed" ? (
                <button
                  type="button"
                  className="btn-ghost mt-4"
                  disabled={cancel.isPending}
                  onClick={() => cancel.mutate(booking.id)}
                >
                  Cancel booking
                </button>
              ) : null}
              {cancel.isError && cancel.variables === booking.id ? (
                <div className="mt-3">
                  <ErrorNote>{cancel.error instanceof Error ? cancel.error.message : "Could not cancel."}</ErrorNote>
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
    </div>
  );
}
