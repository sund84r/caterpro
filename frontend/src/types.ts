export type Role = "customer" | "staff" | "admin" | "superadmin";

export type Account = {
  id: number;
  name: string;
  phone: string;
  role: Role;
};

export type SessionResponse = {
  token: string;
  account: Account;
};

export type Category = {
  id: number;
  name: string;
  display_order: number;
  is_active: boolean;
};

export type Dietary = "veg" | "non_veg" | "vegan";
export type Unit = "plate" | "tray" | "piece";

export type MenuItem = {
  id: number;
  category_id: number;
  category_name: string;
  name: string;
  description: string;
  dietary: Dietary;
  unit: Unit;
  price: number;
  min_quantity: number;
  min_guests: number;
  photo_url: string | null;
  is_available: boolean;
  display_order: number;
};

export type SlotAvailability = "open" | "full" | "closed";

export type MealSlot = {
  id: number;
  name: string;
  start_time: string;
  end_time: string;
  capacity: number;
  booked_count: number;
  remaining: number;
  availability: SlotAvailability;
};

export type BookingStatus = "pending" | "confirmed" | "preparing" | "dispatched" | "completed" | "cancelled";

export type BookingItem = {
  id: number;
  menu_item_id: number | null;
  item_name: string;
  dietary: Dietary;
  unit: Unit;
  quantity: number;
  unit_price: number;
  line_total: number;
};

export type Booking = {
  id: number;
  code: string;
  event_type: string;
  event_date: string;
  meal_slot: {
    id: number;
    name: string;
    start_time: string;
    end_time: string;
  };
  guest_count: number;
  service_style: string;
  venue_address: string;
  contact_phone: string;
  notes: string;
  subtotal: number;
  total: number;
  status: BookingStatus;
  items: BookingItem[];
  customer_name: string;
  customer_phone: string;
  created_at: string;
  updated_at: string;
};

export type ShopMeta = {
  timezone: string;
  today: string;
  suggested_date: string;
  now: string;
  event_types: string[];
  service_styles: string[];
  statuses: BookingStatus[];
};
