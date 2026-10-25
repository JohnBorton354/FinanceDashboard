import { useState, useRef } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Upload, FileText, Check, AlertTriangle, Plus } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Select } from '../components/Select';
import { Input } from '../components/Input';

interface PreviewTransaction {
  date: string;
  amount: number;
  description: string;
  type: string;
  category: string;
  subcategory?: string;
  is_duplicate: boolean;
  selected: boolean;
}

const SOURCE_TYPES = [
  { value: 'credit_card', label: 'Credit Card' },
  { value: 'income_statement', label: 'Income Statement' },
  { value: 'other', label: 'Other' },
];

export default function Import() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<PreviewTransaction[]>([]);
  const [fileName, setFileName] = useState<string>('');
  const [fileHash, setFileHash] = useState<string>('');
  const [dateRange, setDateRange] = useState<{ start?: string; end?: string }>({});
  const [duplicateImport, setDuplicateImport] = useState<{ filename: string; source_name: string; created_at: string } | null>(null);
  const [gapWarning, setGapWarning] = useState<{ previous_import_end: string; this_import_start: string } | null>(null);

  const [sourceId, setSourceId] = useState<number | ''>('');
  const [showNewSource, setShowNewSource] = useState(false);
  const [newSourceName, setNewSourceName] = useState('');
  const [newSourceType, setNewSourceType] = useState('credit_card');

  const { data: sources = [] } = useQuery({ queryKey: ['import-sources'], queryFn: api.importSources.list });
  const { data: history = [] } = useQuery({
    queryKey: ['import-history', sourceId],
    queryFn: () => api.importSources.history(sourceId as number),
    enabled: typeof sourceId === 'number',
  });
  const { data: gapsData } = useQuery({
    queryKey: ['import-gaps', sourceId],
    queryFn: () => api.importSources.gaps(sourceId as number),
    enabled: typeof sourceId === 'number',
  });
  const gaps = gapsData?.gaps ?? [];

  const createSourceMutation = useMutation({
    mutationFn: () => api.importSources.create(newSourceName, newSourceType),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['import-sources'] });
      setSourceId(created.id);
      setShowNewSource(false);
      setNewSourceName('');
    },
  });

  const previewMutation = useMutation({
    mutationFn: (file: File) => api.import.preview(file, typeof sourceId === 'number' ? sourceId : undefined),
    onSuccess: (data) => {
      setPreview(
        data.transactions.map((tx) => ({
          ...tx,
          selected: !tx.is_duplicate,
        }))
      );
      setFileHash(data.file_hash);
      setDateRange({ start: data.date_range_start, end: data.date_range_end });
      setDuplicateImport(data.duplicate_import ?? null);
      setGapWarning(data.gap_warning ?? null);
    },
  });

  const importMutation = useMutation({
    mutationFn: () => {
      const selected = preview
        .filter((tx) => tx.selected)
        .map(({ date, amount, description, type, category, subcategory }) => ({
          date,
          amount,
          description,
          type: type as 'Income' | 'Expense' | 'Contribution',
          category,
          subcategory,
        }));
      return api.import.confirm(selected, typeof sourceId === 'number' ? sourceId : undefined, fileName, fileHash);
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['import-history', sourceId] });
      queryClient.invalidateQueries({ queryKey: ['import-gaps', sourceId] });
      alert(`Imported ${data.imported} transaction(s)`);
      setPreview([]);
      setFileName('');
      setFileHash('');
      setDateRange({});
      setDuplicateImport(null);
      setGapWarning(null);
    },
  });

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setFileName(file.name);
      previewMutation.mutate(file);
    }
  };

  const toggleTransaction = (index: number) => {
    setPreview((prev) =>
      prev.map((tx, i) => (i === index ? { ...tx, selected: !tx.selected } : tx))
    );
  };

  const toggleAll = (selected: boolean) => {
    setPreview((prev) => prev.map((tx) => ({ ...tx, selected })));
  };

  const selectedCount = preview.filter((tx) => tx.selected).length;
  const duplicateCount = preview.filter((tx) => tx.is_duplicate).length;

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-6">Import Transactions</h1>

      {/* Source selection */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mb-6">
        <h2 className="font-semibold mb-3">Import Source</h2>
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <Select
              label="Source (e.g. Capital One, employer income statement)"
              value={sourceId === '' ? '' : String(sourceId)}
              onChange={(e) => setSourceId(e.target.value ? parseInt(e.target.value, 10) : '')}
              options={[{ value: '', label: 'No source (skip tracking)' }, ...sources.map((s) => ({ value: String(s.id), label: s.name }))]}
            />
          </div>
          <Button variant="secondary" onClick={() => setShowNewSource((v) => !v)}>
            <Plus size={16} className="mr-1" />
            New Source
          </Button>
        </div>
        {showNewSource && (
          <div className="flex items-end gap-2 mt-3">
            <div className="flex-1">
              <Input label="Name" value={newSourceName} onChange={(e) => setNewSourceName(e.target.value)} />
            </div>
            <div className="w-48">
              <Select label="Type" value={newSourceType} onChange={(e) => setNewSourceType(e.target.value)} options={SOURCE_TYPES} />
            </div>
            <Button onClick={() => createSourceMutation.mutate()} disabled={!newSourceName.trim()}>
              Create
            </Button>
          </div>
        )}

        {typeof sourceId === 'number' && history.length > 0 && (
          <div className="mt-4 text-sm">
            <div className="text-gray-400 mb-1">Import history for this source:</div>
            <div className="space-y-1 max-h-32 overflow-auto">
              {history.map((h) => (
                <div key={h.id} className="flex justify-between text-gray-300">
                  <span>{h.filename}</span>
                  <span>{h.date_range_start} → {h.date_range_end} ({h.row_count} rows)</span>
                </div>
              ))}
            </div>
            {gaps.length > 0 && (
              <div className="mt-2 text-yellow-400 flex items-start gap-1">
                <AlertTriangle size={14} className="mt-0.5 flex-shrink-0" />
                <span>
                  Gap{gaps.length > 1 ? 's' : ''} detected: {gaps.map((g) => `${g.gap_start} to ${g.gap_end}`).join(', ')}
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Upload Section */}
      <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 mb-6">
        <div className="text-center">
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            onChange={handleFileSelect}
            className="hidden"
          />
          <div
            className="border-2 border-dashed border-gray-600 rounded-lg p-8 cursor-pointer hover:border-primary transition-colors"
            onClick={() => fileInputRef.current?.click()}
          >
            <Upload size={48} className="mx-auto mb-4 text-gray-400" />
            <p className="text-lg mb-2">Click to upload a CSV file</p>
            <p className="text-sm text-gray-400">
              Supported columns: date, amount, description, type, category, subcategory
            </p>
          </div>

          {fileName && (
            <div className="mt-4 flex items-center justify-center gap-2 text-primary">
              <FileText size={20} />
              <span>{fileName}</span>
              {dateRange.start && (
                <span className="text-gray-400 text-sm">({dateRange.start} → {dateRange.end})</span>
              )}
            </div>
          )}

          {duplicateImport && (
            <div className="mt-4 bg-red-900/30 border border-red-700 rounded p-3 text-left text-sm text-red-300 flex items-start gap-2">
              <AlertTriangle size={16} className="mt-0.5 flex-shrink-0" />
              <span>
                This exact file was already imported as <strong>{duplicateImport.filename}</strong> under{' '}
                <strong>{duplicateImport.source_name}</strong> on {duplicateImport.created_at}. You can still
                proceed below if this is intentional.
              </span>
            </div>
          )}

          {gapWarning && (
            <div className="mt-4 bg-yellow-900/30 border border-yellow-700 rounded p-3 text-left text-sm text-yellow-300 flex items-start gap-2">
              <AlertTriangle size={16} className="mt-0.5 flex-shrink-0" />
              <span>
                This source's last import ended {gapWarning.previous_import_end}, but this file starts{' '}
                {gapWarning.this_import_start} - there may be a gap in coverage.
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Export Section */}
      <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 mb-6">
        <div className="flex justify-between items-center">
          <div>
            <h2 className="font-semibold">Export Transactions</h2>
            <p className="text-sm text-gray-400">Download all transactions as CSV</p>
          </div>
          <a href={api.export.csv()} download>
            <Button variant="secondary">Download CSV</Button>
          </a>
        </div>
      </div>

      {/* Preview */}
      {preview.length > 0 && (
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <div className="p-4 border-b border-gray-700 flex justify-between items-center">
            <div>
              <h2 className="font-semibold">Preview ({preview.length} transactions)</h2>
              {duplicateCount > 0 && (
                <p className="text-sm text-yellow-400 flex items-center gap-1">
                  <AlertTriangle size={16} />
                  {duplicateCount} potential duplicate(s) detected
                </p>
              )}
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={() => toggleAll(true)}>
                Select All
              </Button>
              <Button variant="secondary" size="sm" onClick={() => toggleAll(false)}>
                Deselect All
              </Button>
            </div>
          </div>

          <div className="max-h-96 overflow-auto">
            <table className="w-full">
              <thead className="bg-gray-700 sticky top-0">
                <tr>
                  <th className="text-left p-3 w-10"></th>
                  <th className="text-left p-3">Date</th>
                  <th className="text-left p-3">Description</th>
                  <th className="text-left p-3">Category</th>
                  <th className="text-left p-3">Type</th>
                  <th className="text-right p-3">Amount</th>
                  <th className="text-left p-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {preview.map((tx, index) => (
                  <tr
                    key={index}
                    className={`border-t border-gray-700 hover:bg-gray-700/50 ${
                      tx.is_duplicate ? 'bg-yellow-900/20' : ''
                    }`}
                  >
                    <td className="p-3">
                      <input
                        type="checkbox"
                        checked={tx.selected}
                        onChange={() => toggleTransaction(index)}
                        className="rounded"
                      />
                    </td>
                    <td className="p-3">{tx.date}</td>
                    <td className="p-3">{tx.description}</td>
                    <td className="p-3">{tx.category}</td>
                    <td className="p-3">{tx.type}</td>
                    <td className="p-3 text-right">${tx.amount.toFixed(2)}</td>
                    <td className="p-3">
                      {tx.is_duplicate ? (
                        <span className="text-yellow-400 text-sm flex items-center gap-1">
                          <AlertTriangle size={14} />
                          Duplicate
                        </span>
                      ) : (
                        <span className="text-green-400 text-sm flex items-center gap-1">
                          <Check size={14} />
                          New
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="p-4 border-t border-gray-700 flex justify-between items-center">
            <span className="text-gray-400">{selectedCount} transactions selected</span>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                onClick={() => {
                  setPreview([]);
                  setFileName('');
                  setFileHash('');
                  setDateRange({});
                  setDuplicateImport(null);
                  setGapWarning(null);
                }}
              >
                Cancel
              </Button>
              <Button
                variant="success"
                onClick={() => importMutation.mutate()}
                disabled={selectedCount === 0 || importMutation.isPending}
              >
                {importMutation.isPending ? 'Importing...' : `Import ${selectedCount} Transactions`}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
