import { useEffect, useState } from 'react';

// Delays committing a fast-changing value (e.g. live form input) until it's
// stopped changing for delayMs - keeps live-lookup queries (price quotes,
// tax what-ifs, category prediction) from firing on every single keystroke.
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}
