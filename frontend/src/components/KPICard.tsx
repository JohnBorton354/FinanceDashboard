interface KPICardProps {
  title: string;
  value?: number;
  positive?: boolean;
  negative?: boolean;
  format?: 'currency' | 'number' | 'percent';
}

export function KPICard({ title, value, positive, negative, format = 'currency' }: KPICardProps) {
  const colorClass = positive ? 'text-green-400' : negative ? 'text-red-400' : 'text-white';

  const formatValue = (val: number | undefined) => {
    if (val === undefined) return '—';
    switch (format) {
      case 'currency':
        return `$${val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
      case 'percent':
        return `${val.toFixed(1)}%`;
      default:
        return val.toLocaleString();
    }
  };

  return (
    <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
      <div className="text-gray-400 text-sm mb-1">{title}</div>
      <div className={`text-2xl font-bold ${colorClass}`}>
        {formatValue(value)}
      </div>
    </div>
  );
}
