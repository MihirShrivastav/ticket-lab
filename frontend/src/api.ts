import type { Booking, Event, Hold, Show } from "./types";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...options?.headers },
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      message = (await response.json()).detail || message;
    } catch {
      /* Keep HTTP message. */
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  events: () => request<Event[]>("/api/events"),
  event: (id: number) => request<Event>(`/api/events/${id}`),
  show: (id: number) => request<Show>(`/api/shows/${id}`),
  hold: (show_id: number, seat_ids: number[]) =>
    request<{ hold_id: number; expires_at: string }>("/api/holds", {
      method: "POST",
      body: JSON.stringify({ show_id, seat_ids }),
    }),
  getHold: (id: number) => request<Hold>(`/api/holds/${id}`),
  cancelHold: (id: number) =>
    request<{ status: string }>(`/api/holds/${id}/cancel`, { method: "POST" }),
  confirm: (id: number) =>
    request<{ order_id: number; total_cents: number; currency: "USD" }>(
      `/api/holds/${id}/confirm`,
      { method: "POST" },
    ),
  bookings: () => request<Booking[]>("/api/bookings"),
};
