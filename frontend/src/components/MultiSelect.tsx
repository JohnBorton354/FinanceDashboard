import { useEffect, useRef, useState } from 'react';

interface MultiSelectProps {
  label?: string;
  options: { value: string; label: string }[];
  selected: string[];
  onChange: (selected: string[]) => void;
  placeholder?: string;
  className?: string;
}

// A checkbox-list dropdown, styled to match Select.tsx - native
// <select multiple> works but requires ctrl/cmd-click and shows no "N
// selected" summary, which is a poor filter UX compared to this.
export function MultiSelect({ label, options, selected, onChange, placeholder = 'All', className = '' }: MultiSelectProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [open]);

  const toggleValue = (value: string) => {
    if (selected.includes(value)) {
      onChange(selected.filter((v) => v !== value));
    } else {
      onChange([...selected, value]);
    }
  };

  const summary = selected.length === 0
    ? placeholder
    : selected.length === 1
    ? selected[0]
    : `${selected.length} selected`;

  return (
    <div className={`relative space-y-1 ${className}`} ref={containerRef}>
      {label && <label className="block text-sm text-gray-300">{label}</label>}
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-left focus:outline-none focus:border-primary transition-colors flex items-center justify-between gap-2"
      >
        <span className={selected.length === 0 ? 'text-gray-400' : ''}>{summary}</span>
        <span className="text-gray-400 text-xs">▾</span>
      </button>
      {open && (
        <div className="absolute z-20 mt-1 w-full max-h-64 overflow-auto bg-gray-700 border border-gray-600 rounded shadow-lg">
          {selected.length > 0 && (
            <button
              type="button"
              onClick={() => onChange([])}
              className="w-full text-left px-3 py-1.5 text-xs text-primary hover:bg-gray-600 border-b border-gray-600"
            >
              Clear all
            </button>
          )}
          {options.length === 0 ? (
            <div className="px-3 py-2 text-sm text-gray-400">No options</div>
          ) : (
            options.map((opt) => (
              <label
                key={opt.value}
                className="flex items-center gap-2 px-3 py-1.5 text-sm hover:bg-gray-600 cursor-pointer"
              >
                <input
                  type="checkbox"
                  checked={selected.includes(opt.value)}
                  onChange={() => toggleValue(opt.value)}
                  className="rounded"
                />
                {opt.label}
              </label>
            ))
          )}
        </div>
      )}
    </div>
  );
}
