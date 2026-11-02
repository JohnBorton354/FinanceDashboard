import { useState, useRef } from 'react';
import { useMutation, useQuery, useQueries, useQueryClient } from '@tanstack/react-query';
import { Upload, FileText, Check, AlertTriangle, Plus, ChevronDown, ChevronRight } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Select } from '../components/Select';
import { Input } from '../components/Input';
import type { ImportSource, ImportHistoryEntry, ImportGap, ImportSourceStats } from '../types';

interface PreviewTransaction {
  date: string;
  amount: number;
  description: string;
  type: string;
  category: string;
  subcategory?: string;
  is_duplicate: boolean;
  selected: boolean;
  source_name: string | null;
  // True when category/subcategory were auto-filled by the category-
  // prediction matcher (the CSV row itself had no category) - distinct
  // styling + an editable dropdown so a wrong guess can be corrected
  // before confirming the import, rather than silently trusted.
  predicted?: boolean;
}

const PREVIEW_TRANSACTION_TYPES = ['Expense', 'Income', 'Contribution'];

const SOURCE_TYPES = [
  { value: 'credit_card', label: 'Credit Card' },
  { value: 'income_statement', label: 'Income Statement' },
  { value: 'other', label: 'Other' },
];

const SOURCE_TYPE_LABELS: Record<string, string> = {
  credit_card: 'Credit Card',
  income_statement: 'Income Statement',
  other: 'Other',
};

type ViewMode = 'import' | 'coverage';

function SourceCoverageRow({
  source, stats, history, gaps, expanded, onToggle,
}: {
  source: ImportSource;
  stats?: ImportSourceStats;
  history: ImportHistoryEntry[];
  gaps: ImportGap[];
  expanded: boolean;
  onToggle: () => void;
}) {
  return (
    <>
      <tr className="border-t border-gray-700 hover:bg-gray-700/30 cursor-pointer" onClick={onToggle}>
        <td className="p-3 font-medium">
          <span className="inline-flex items-center gap-1">
            {expanded ? <ChevronDown size={14} className="text-gray-400" /> : <ChevronRight size={14} className="text-gray-400" />}
            {source.name}
          </span>
        </td>
        <td className="p-3 text-gray-400">{SOURCE_TYPE_LABELS[source.source_type] ?? source.source_type}</td>
        <td className="p-3 text-right">{stats?.count ?? '…'}</td>
        <td className="p-3 text-right text-sm">
          {stats?.min_date && stats?.max_date ? `${stats.min_date} → ${stats.max_date}` : 'No transactions'}
        </td>
        <td className="p-3 text-center">
          {gaps.length === 0 ? (
            <span className="inline-flex items-center gap-1 text-green-400">
              <Check size={16} /> Continuous
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-yellow-400">
              <AlertTriangle size={16} /> {gaps.length} gap{gaps.length > 1 ? 's' : ''}
            </span>
          )}
        </td>
      </tr>
      {expanded && (
        <tr className="bg-gray-900/40">
          <td colSpan={5} className="p-4">
            <div className="grid grid-cols-2 gap-6">
              <div>
                <div className="text-xs font-semibold text-gray-400 mb-2">Imported Files</div>
                {history.length === 0 ? (
                  <div className="text-sm text-gray-500">No files imported under this source yet.</div>
                ) : (
                  <div className="space-y-1 max-h-48 overflow-auto">
                    {history.map((h) => (
                      <div key={h.id} className="flex justify-between gap-4 text-sm">
                        <span className="text-gray-300">{h.filename}</span>
                        <span className="text-gray-400 flex-shrink-0">
                          {h.date_range_start} → {h.date_range_end} ({h.row_count} rows)
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <div>
                <div className="text-xs font-semibold text-gray-400 mb-2">Coverage Gaps</div>
                {gaps.length === 0 ? (
                  <div className="text-sm text-gray-500">No gaps detected between imports.</div>
                ) : (
                  <div className="space-y-1 max-h-48 overflow-auto">
                    {gaps.map((g, i) => (
                      <div key={i} className="text-sm text-yellow-400 flex items-center gap-1">
                        <AlertTriangle size={14} className="flex-shrink-0" />
                        {g.gap_start} to {g.gap_end}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export default function Import() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [viewMode, setViewMode] = useState<ViewMode>('import');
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
  const [expandedSources, setExpandedSources] = useState<Set<number>>(new Set());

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

  // For the editable category dropdown on predicted (auto-filled) preview
  // rows - scoped per transaction type since categories are type-specific.
  const categoriesByTypeResults = useQueries({
    queries: PREVIEW_TRANSACTION_TYPES.map((t) => ({
      queryKey: ['categories', t],
      queryFn: () => api.categories.list(t),
    })),
  });
  const categoriesByType: Record<string, string[]> = {};
  PREVIEW_TRANSACTION_TYPES.forEach((t, i) => {
    categoriesByType[t] = categoriesByTypeResults[i].data?.categories ?? [];
  });

  // Coverage tab: stats/history/gaps for every source at once
  const coverageStats = useQueries({
    queries: sources.map((s) => ({ queryKey: ['import-stats', s.id], queryFn: () => api.importSources.stats(s.id) })),
  });
  const coverageHistory = useQueries({
    queries: sources.map((s) => ({ queryKey: ['import-history', s.id], queryFn: () => api.importSources.history(s.id) })),
  });
  const coverageGaps = useQueries({
    queries: sources.map((s) => ({ queryKey: ['import-gaps', s.id], queryFn: () => api.importSources.gaps(s.id) })),
  });

  const toggleSourceExpanded = (id: number) => {
    setExpandedSources((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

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
    onSuccess: async (data) => {
      const initialPreview: PreviewTransaction[] = data.transactions.map((tx) => ({
        ...tx,
        selected: !tx.is_duplicate,
      }));
      setPreview(initialPreview);
      setFileHash(data.file_hash);
      setDateRange({ start: data.date_range_start, end: data.date_range_end });
      setDuplicateImport(data.duplicate_import ?? null);
      setGapWarning(data.gap_warning ?? null);

      // Auto-fill blank categories (the CSV row itself didn't have one)
      // using the existing category-prediction matcher. Rows that already
      // had a category from the CSV are left untouched.
      const blankDescriptions = [...new Set(initialPreview.filter((tx) => !tx.category).map((tx) => tx.description))];
      if (blankDescriptions.length === 0) return;
      try {
        const predictions = await api.transactions.predictBatch(blankDescriptions);
        setPreview((prev) =>
          prev.map((tx) => {
            if (tx.category) return tx;
            const prediction = predictions[tx.description];
            if (!prediction) return tx;
            return {
              ...tx,
              category: prediction.category,
              subcategory: prediction.subcategory ?? tx.subcategory,
              predicted: true,
            };
          })
        );
      } catch {
        // Prediction is a nice-to-have, not required for import - leave
        // categories blank (as before) if it fails for any reason.
      }
    },
  });

  const importMutation = useMutation({
    mutationFn: () => {
      // Send every previewed row (not just checked ones) - unchecked duplicates
      // still need to reach the backend so the existing transaction they match
      // gets associated with the chosen source.
      const rows = preview.map(({ date, amount, description, type, category, subcategory, selected, is_duplicate, source_name }) => ({
        date,
        amount,
        description,
        type: type as 'Income' | 'Expense' | 'Contribution',
        category,
        subcategory,
        selected,
        is_duplicate,
        source_name,
      }));
      return api.import.confirm(rows, typeof sourceId === 'number' ? sourceId : undefined, fileName, fileHash);
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['import-history'] });
      queryClient.invalidateQueries({ queryKey: ['import-gaps'] });
      queryClient.invalidateQueries({ queryKey: ['import-stats'] });
      const associatedMsg = data.associated > 0 ? `, associated ${data.associated} existing duplicate(s) with this source` : '';
      alert(`Imported ${data.imported} transaction(s)${associatedMsg}`);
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

  const updatePreviewCategory = (index: number, category: string) => {
    setPreview((prev) => prev.map((tx, i) => (i === index ? { ...tx, category } : tx)));
  };

  const toggleAll = (selected: boolean) => {
    setPreview((prev) => prev.map((tx) => ({ ...tx, selected })));
  };

  const selectedCount = preview.filter((tx) => tx.selected).length;
  const duplicateCount = preview.filter((tx) => tx.is_duplicate).length;

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-6">Import Transactions</h1>

      <div className="flex gap-2 border-b border-gray-700 pb-2 mb-6">
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'import' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('import')}
        >
          Import
        </button>
        <button
          className={`px-4 py-2 rounded-t font-medium ${viewMode === 'coverage' ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}
          onClick={() => setViewMode('coverage')}
        >
          Coverage
        </button>
      </div>

      {viewMode === 'coverage' && (
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <div className="p-4 border-b border-gray-700">
            <h2 className="font-semibold">Coverage by Source</h2>
            <p className="text-xs text-gray-400 mt-1">Click a source to see its imported files and any gaps in coverage.</p>
          </div>
          {sources.length === 0 ? (
            <div className="p-8 text-center text-gray-400">
              No import sources yet. Go to "Import" and create one when uploading a file.
            </div>
          ) : (
            <table className="w-full">
              <thead className="bg-gray-700">
                <tr>
                  <th className="text-left p-3">Source</th>
                  <th className="text-left p-3">Type</th>
                  <th className="text-right p-3">Transactions</th>
                  <th className="text-right p-3">Coverage</th>
                  <th className="text-center p-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {sources.map((source, i) => (
                  <SourceCoverageRow
                    key={source.id}
                    source={source}
                    stats={coverageStats[i]?.data}
                    history={coverageHistory[i]?.data ?? []}
                    gaps={coverageGaps[i]?.data?.gaps ?? []}
                    expanded={expandedSources.has(source.id)}
                    onToggle={() => toggleSourceExpanded(source.id)}
                  />
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {viewMode === 'import' && (
        <>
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
                  <br />
                  Also supports separate Debit/Credit columns (e.g. Capital One exports) - only
                  Debit (purchases) is imported, Credit (payments/refunds) is skipped.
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
                      {duplicateCount} potential duplicate(s) detected - left unchecked, they'll still be
                      associated with the chosen source instead of re-imported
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
                        <td className="p-3">
                          {tx.predicted ? (
                            <div className="flex items-center gap-1">
                              <select
                                value={tx.category}
                                onChange={(e) => updatePreviewCategory(index, e.target.value)}
                                className="bg-gray-700 border border-primary/40 rounded px-2 py-1 text-sm"
                                title="Category guessed from similar past transactions - verify or correct it"
                              >
                                {!categoriesByType[tx.type]?.includes(tx.category) && (
                                  <option value={tx.category}>{tx.category}</option>
                                )}
                                {(categoriesByType[tx.type] ?? []).map((c) => (
                                  <option key={c} value={c}>{c}</option>
                                ))}
                              </select>
                              <span className="text-primary text-xs" title="Auto-filled by category prediction">predicted</span>
                            </div>
                          ) : (
                            tx.category
                          )}
                        </td>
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
                    disabled={preview.length === 0 || importMutation.isPending}
                  >
                    {importMutation.isPending ? 'Importing...' : `Import ${selectedCount} Transactions`}
                  </Button>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
