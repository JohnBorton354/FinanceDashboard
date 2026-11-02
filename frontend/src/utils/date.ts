// `new Date("YYYY-MM-DD")` parses the string as UTC midnight (per the ECMAScript
// spec), not local midnight. Every value from this app's API is a date-only
// "YYYY-MM-DD" string, so in any timezone behind UTC, formatting/inspecting it
// via the native Date constructor silently shows the previous day. Parse the
// components directly as local time instead.
export function parseLocalDate(dateStr: string): Date {
  const datePart = dateStr.split('T')[0];
  const [year, month, day] = datePart.split('-').map(Number);
  return new Date(year, month - 1, day);
}

export function formatDate(dateStr: string, options?: Intl.DateTimeFormatOptions): string {
  return parseLocalDate(dateStr).toLocaleDateString(undefined, options);
}
