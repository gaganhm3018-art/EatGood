/**
 * Shared display constants for menus, meal ratings, and complaints.
 */

export const DAY_NAMES = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

export const MEAL_TYPES = [
  { key: "breakfast", label: "Breakfast", time: "7:30 – 9:30 AM" },
  { key: "lunch", label: "Lunch", time: "12:30 – 2:30 PM" },
  { key: "snacks", label: "Snacks", time: "4:30 – 6:00 PM" },
  { key: "dinner", label: "Dinner", time: "7:30 – 9:30 PM" },
];

export const COMPLAINT_CATEGORIES = [
  { key: "food_quality", label: "Food Quality" },
  { key: "hygiene", label: "Hygiene" },
  { key: "quantity", label: "Quantity" },
  { key: "service", label: "Service" },
  { key: "other", label: "Other" },
];

export const CATEGORY_LABEL = Object.fromEntries(
  COMPLAINT_CATEGORIES.map((c) => [c.key, c.label])
);

export const COMPLAINT_STATUSES = [
  { key: "open", label: "Open" },
  { key: "in_progress", label: "In Progress" },
  { key: "resolved", label: "Resolved" },
];

export function formatDateTime(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}
