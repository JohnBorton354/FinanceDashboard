import { useState, useRef, useMemo } from 'react';
import { useMutation, useQuery, useQueries, useQueryClient } from '@tanstack/react-query';
import { Upload, FileText, Check, AlertTriangle, Plus, ChevronDown, ChevronRight, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Select } from '../components/Select';
import { Input } from '../components/Input';
import type { ImportSource, ImportHistoryEntry, ImportGap, ImportSourceStats, CashbackRule, CashbackEarnedResult } from '../types';

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

interface PreviewTransaction {
  date: string;
  amount: number;
  description: string;
  type: string;
  // The CSV's own untouched "Type" tag (e.g. Chase's Sale/Payment/Return) -
  // NOT this app's Expense/Income/Contribution type (that's `type`, already
  // normalized by the backend). Kept only for the payment-detection
  // heuristic below.
  raw_type: string;
  category: string;
  subcategory?: string;
  is_duplicate: boolean;
  // Same amount+description as an existing transaction, but NOT the same
  // date (that's is_duplicate above, the strict signal). A softer "you
  // might want to double check this one" flag - deliberately doesn't
  // affect selected/is_duplicate, since a recurring charge (same amount
  // and description every month) would otherwise look identical to a
  // true duplicate.
  possible_duplicate: boolean;
  selected: boolean;
  source_name: string | null;
  // True when category/subcategory were auto-filled by the category-
  // prediction matcher (the CSV row itself had no category) - distinct
  // styling + an editable dropdown so a wrong guess can be corrected
  // before confirming the import, rather than silently trusted.
  predicted?: boolean;
  // How confident the prediction matcher was - 'exact'/'normalized' render
  // the same as each other (both deterministic, rule-based matches),
  // 'fuzzy' (a similarity-scored guess) renders visibly less certain. Only
  // meaningful when predicted is true.
  predictionConfidence?: 'exact' | 'normalized' | 'fuzzy';
  // True when neither the CSV's own category (e.g. a card issuer's generic
  // "Food & Drink" bucket, which isn't one of this app's configured
  // categories) nor the description-prediction matcher could place this row
  // into an existing category - category was cleared so it's obviously
  // incomplete, and the dropdown always renders so it's a one-click fix.
  needsCategory?: boolean;
  // True when the row looks like a credit-card payment ("Payment Thank
  // You-Mobile", autopay, etc.) rather than real spending - starts
  // unchecked like a duplicate, so the common case of a card's own payment
  // showing up in its own statement doesn't need to be caught by hand.
  looksLikePayment?: boolean;
}

// Card-issuer CSVs (Chase confirmed, likely others) tag a payment-received
// row with Type="Payment" and/or a description like "Payment Thank
// You-Mobile" - these represent paying the card down from a bank account,
// not a purchase, and shouldn't be imported as a transaction by default.
function looksLikeCardPayment(tx: { raw_type: string; description: string }): boolean {
  const rawType = tx.raw_type.toLowerCase();
  const desc = tx.description.toLowerCase();
  if (rawType === 'payment') return true;
  return ['thank you', 'autopay', 'automatic payment', 'online payment'].some((p) => desc.includes(p));
}

// The confirm endpoint parses `date` as a strict date field - unlike a
// per-row backend failure, a single malformed date string there rejects
// the ENTIRE request (nothing imports, nothing explained). Caught
// client-side first so that can never happen - see the Import button.
function isValidPreviewDate(date: string): boolean {
  return /^\d{4}-\d{2}-\d{2}$/.test(date);
}

const PREVIEW_TRANSACTION_TYPES = ['Expense', 'Income', 'Contribution'];

// Semantic roles the backend resolves CSV columns into (see COLUMN_ALIASES
// in api/main.py) - order here is the display order in the mapping panel.
const COLUMN_ROLE_LABELS: Record<string, string> = {
  transaction_date: 'Transaction / Purchase Date',
  posted_date: 'Posted Date',
  description: 'Description',
  amount: 'Amount',
  debit: 'Debit',
  credit: 'Credit',
  category: 'Category',
  subcategory: 'Subcategory',
  raw_type: 'Type (raw, e.g. Sale/Payment)',
  source: 'Source',
};
const COLUMN_ROLES = Object.keys(COLUMN_ROLE_LABELS);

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
  cashbackRules, cashbackEarned, expenseCategories, onAddRule, onDeleteRule, addRulePending,
}: {
  source: ImportSource;
  stats?: ImportSourceStats;
  history: ImportHistoryEntry[];
  gaps: ImportGap[];
  expanded: boolean;
  onToggle: () => void;
  cashbackRules: CashbackRule[];
  cashbackEarned?: CashbackEarnedResult;
  expenseCategories: string[];
  onAddRule: (category: string | null, rate: number) => void;
  onDeleteRule: (ruleId: number) => void;
  addRulePending: boolean;
}) {
  const [ruleCategory, setRuleCategory] = useState('');
  const [ruleRate, setRuleRate] = useState('');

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

            {source.source_type === 'credit_card' && (
              <div className="border-t border-gray-700 mt-4 pt-4">
                <div className="flex justify-between items-center mb-2">
                  <div className="text-xs font-semibold text-gray-400">Cash-Back Rules</div>
                  {cashbackEarned && (
                    <div className="text-sm">
                      Earned so far: <span className="text-green-400 font-semibold">{formatMoney(cashbackEarned.total_earned)}</span>
                    </div>
                  )}
                </div>

                {cashbackRules.length > 0 ? (
                  <div className="space-y-1 mb-3">
                    {cashbackRules.map((r) => {
                      const matched = cashbackEarned?.by_category.find((c) => c.category === r.category);
                      return (
                        <div key={r.id} className="flex items-center justify-between text-sm bg-gray-800/60 rounded px-2 py-1">
                          <span className="text-gray-300">
                            {r.category ?? <em className="text-gray-400">Everything else</em>} - {r.rate}%
                            {matched && (
                              <span className="text-gray-500 ml-2">
                                ({formatMoney(matched.spent)} spent → {formatMoney(matched.earned)} earned)
                              </span>
                            )}
                          </span>
                          <button
                            className="p-1 hover:bg-red-600 rounded"
                            onClick={() => onDeleteRule(r.id)}
                            title="Delete rule"
                          >
                            <Trash2 size={12} />
                          </button>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="text-sm text-gray-500 mb-3">No cash-back rules set for this card yet.</div>
                )}

                {cashbackEarned && cashbackEarned.unmatched_spent > 0 && (
                  <div className="text-xs text-gray-500 mb-3">
                    {formatMoney(cashbackEarned.unmatched_spent)} spent in categories with no rule - not counted above.
                  </div>
                )}

                <div className="flex items-end gap-2">
                  <Select
                    value={ruleCategory}
                    onChange={(e) => setRuleCategory(e.target.value)}
                    options={[
                      { value: '', label: 'Everything else (catch-all)' },
                      ...expenseCategories.map((c) => ({ value: c, label: c })),
                    ]}
                    className="flex-1"
                  />
                  <Input
                    type="number"
                    step="0.1"
                    placeholder="Rate %"
                    value={ruleRate}
                    onChange={(e) => setRuleRate(e.target.value)}
                    className="w-24"
                  />
                  <Button
                    size="sm"
                    disabled={!ruleRate || addRulePending}
                    onClick={() => {
                      onAddRule(ruleCategory || null, parseFloat(ruleRate) || 0);
                      setRuleCategory('');
                      setRuleRate('');
                    }}
                  >
                    Add
                  </Button>
                </div>
              </div>
            )}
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
  const [previewSearch, setPreviewSearch] = useState('');
  const [previewTypeFilter, setPreviewTypeFilter] = useState('');
  const [fileName, setFileName] = useState<string>('');
  const [fileHash, setFileHash] = useState<string>('');
  const [dateRange, setDateRange] = useState<{ start?: string; end?: string }>({});
  const [duplicateImport, setDuplicateImport] = useState<{ filename: string; source_name: string; created_at: string } | null>(null);
  const [gapWarning, setGapWarning] = useState<{ previous_import_end: string; this_import_start: string } | null>(null);

  // Column mapping (IMPORT_CATEGORIZATION_PLAN.html §6) - the uploaded File
  // is retained so a corrected mapping can be re-previewed without asking
  // the user to re-select the file.
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [availableColumns, setAvailableColumns] = useState<string[]>([]);
  const [columnMapping, setColumnMapping] = useState<Record<string, string | null>>({});
  const [showColumnMapping, setShowColumnMapping] = useState(false);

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

  // Valid subcategories for each (type, category) pair actually appearing
  // in the current preview - used to flag a row whose subcategory is
  // missing or doesn't belong to its category, and to populate that row's
  // subcategory dropdown.
  const previewCategoryPairs = useMemo(() => {
    const seen = new Set<string>();
    const pairs: { type: string; category: string }[] = [];
    preview.forEach((tx) => {
      if (!tx.category) return;
      const key = `${tx.type}|${tx.category}`;
      if (!seen.has(key)) {
        seen.add(key);
        pairs.push({ type: tx.type, category: tx.category });
      }
    });
    return pairs;
  }, [preview]);

  const subcategoriesResults = useQueries({
    queries: previewCategoryPairs.map(({ type, category }) => ({
      queryKey: ['subcategories', type, category],
      queryFn: () => api.categories.subcategories(type, category),
    })),
  });
  const subcategoriesByPair: Record<string, string[]> = {};
  previewCategoryPairs.forEach(({ type, category }, i) => {
    subcategoriesByPair[`${type}|${category}`] = subcategoriesResults[i].data?.categories ?? [];
  });

  // A row "needs" a subcategory once it has a category but its subcategory
  // is blank or isn't one of that category's known subcategories - computed
  // live off current state/fetched options rather than stored, so it stays
  // correct as the user edits the category or subcategory dropdowns.
  const rowNeedsSubcategory = (tx: PreviewTransaction): boolean => {
    if (!tx.category) return false;
    const options = subcategoriesByPair[`${tx.type}|${tx.category}`] ?? [];
    return !(tx.subcategory && options.some((s) => s.toLowerCase() === tx.subcategory!.toLowerCase()));
  };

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
  // Cash-back rules/earned - only meaningful for credit_card sources, but
  // fetched for all so indices line up 1:1 with `sources` like the other
  // coverage queries above.
  const coverageCashbackRules = useQueries({
    queries: sources.map((s) => ({
      queryKey: ['cashback-rules', s.id],
      queryFn: () => api.importSources.cashbackRules(s.id),
      enabled: s.source_type === 'credit_card',
    })),
  });
  const coverageCashbackEarned = useQueries({
    queries: sources.map((s) => ({
      queryKey: ['cashback-earned', s.id],
      queryFn: () => api.importSources.cashbackEarned(s.id),
      enabled: s.source_type === 'credit_card',
    })),
  });

  const saveCashbackRuleMutation = useMutation({
    mutationFn: ({ sourceId, category, rate }: { sourceId: number; category: string | null; rate: number }) =>
      api.importSources.saveCashbackRule(sourceId, category, rate),
    onSuccess: (_, { sourceId }) => {
      queryClient.invalidateQueries({ queryKey: ['cashback-rules', sourceId] });
      queryClient.invalidateQueries({ queryKey: ['cashback-earned', sourceId] });
    },
  });

  const deleteCashbackRuleMutation = useMutation({
    mutationFn: ({ ruleId }: { ruleId: number; sourceId: number }) => api.importSources.deleteCashbackRule(ruleId),
    onSuccess: (_, { sourceId }) => {
      queryClient.invalidateQueries({ queryKey: ['cashback-rules', sourceId] });
      queryClient.invalidateQueries({ queryKey: ['cashback-earned', sourceId] });
    },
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
    mutationFn: ({ file, mapping }: { file: File; mapping?: Record<string, string | null> }) =>
      api.import.preview(file, typeof sourceId === 'number' ? sourceId : undefined, mapping),
    onSuccess: async (data) => {
      const initialPreview: PreviewTransaction[] = data.transactions.map((tx) => {
        const looksLikePayment = looksLikeCardPayment(tx);
        return {
          ...tx,
          looksLikePayment,
          selected: !tx.is_duplicate && !tx.possible_duplicate && !looksLikePayment,
        };
      });
      setPreview(initialPreview);
      setFileHash(data.file_hash);
      setDateRange({ start: data.date_range_start, end: data.date_range_end });
      setDuplicateImport(data.duplicate_import ?? null);
      setGapWarning(data.gap_warning ?? null);
      setAvailableColumns(data.available_columns);
      setColumnMapping(data.detected_mapping);

      // Match every row's description against the user's own categories -
      // a category straight from the CSV (e.g. a card issuer's generic
      // "Food & Drink" bucket) isn't necessarily one of the categories
      // actually configured in this app, so it can't be trusted as-is. Rows
      // whose CSV category already matches a known category for their type
      // are left untouched; everything else goes through the description
      // matcher, falling back to a flagged, blank "needs category" state if
      // even that finds no match.
      const isKnownCategory = (type: string, category: string) =>
        !!category && (categoriesByType[type] ?? []).some((c) => c.toLowerCase() === category.toLowerCase());
      const descriptionsNeedingMatch = [...new Set(
        initialPreview.filter((tx) => !isKnownCategory(tx.type, tx.category)).map((tx) => tx.description)
      )];
      if (descriptionsNeedingMatch.length === 0) return;
      try {
        const predictions = await api.transactions.predictBatch(descriptionsNeedingMatch);
        setPreview((prev) =>
          prev.map((tx) => {
            if (isKnownCategory(tx.type, tx.category)) return tx;
            const prediction = predictions[tx.description];
            if (!prediction) {
              return { ...tx, category: '', needsCategory: true };
            }
            return {
              ...tx,
              category: prediction.category,
              subcategory: prediction.subcategory ?? tx.subcategory,
              predicted: true,
              needsCategory: false,
              predictionConfidence: prediction.confidence ?? undefined,
            };
          })
        );
      } catch {
        // Prediction is a nice-to-have, not required for import - leave
        // categories as the CSV provided them (as before) if it fails.
      }
    },
  });

  const importMutation = useMutation({
    mutationFn: () => {
      // Unclassified rows (still flagged needsCategory) are never sent -
      // add_transaction has no required-category check, so sending one
      // would silently create a transaction with a blank category instead
      // of failing loudly. Excluding them here is what keeps them behind
      // in the preview for later, per row index so failed_indices (which
      // is relative to what was actually sent) can be mapped back.
      const sendable = preview
        .map((tx, idx) => ({ tx, idx }))
        .filter(({ tx }) => !tx.needsCategory);
      const originalIndices = sendable.map(({ idx }) => idx);
      const rows = sendable.map(({ tx: { date, amount, description, type, category, subcategory, selected, is_duplicate, source_name } }) => ({
        date,
        // Belt-and-suspenders beyond the backend's own un-signing and the
        // manual-edit guard in updatePreviewAmount: a preview held open in
        // the browser from before either of those fixes landed would still
        // carry negative amounts in memory, and confirm rejects those
        // outright - never send a sign the backend would reject.
        amount: Math.abs(amount),
        description,
        type: type as 'Income' | 'Expense' | 'Contribution',
        category,
        subcategory,
        selected,
        is_duplicate,
        source_name,
      }));
      return api.import.confirm(rows, typeof sourceId === 'number' ? sourceId : undefined, fileName, fileHash)
        .then((data) => ({ ...data, originalIndices }));
    },
    onError: (error) => {
      // Previously silent - a 422 (e.g. a row with an unparseable date
      // slipping past the client-side check) or any other failure here
      // left the user staring at a button that just stopped loading, with
      // zero explanation and zero indication whether their work survived
      // (it does - preview state is untouched on error).
      alert(`Import failed: ${error instanceof Error ? error.message : 'unknown error'}. Nothing was changed - your preview is intact, fix the issue and try again.`);
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      queryClient.invalidateQueries({ queryKey: ['import-history'] });
      queryClient.invalidateQueries({ queryKey: ['import-gaps'] });
      queryClient.invalidateQueries({ queryKey: ['import-stats'] });
      const associatedMsg = data.associated > 0 ? `, associated ${data.associated} existing duplicate(s) with this source` : '';

      // Keep: rows that were never sent (unclassified) and rows that were
      // sent but failed (failed_indices is relative to the sent subset -
      // map back through originalIndices). Everything else succeeded
      // (imported or associated) and drops out of the preview.
      const failedOriginalIndices = new Set(data.failed_indices.map((i: number) => data.originalIndices[i]));
      const keepIndices = new Set<number>();
      preview.forEach((tx, i) => {
        if (tx.needsCategory || failedOriginalIndices.has(i)) keepIndices.add(i);
      });

      if (keepIndices.size > 0) {
        const unclassifiedKept = preview.filter((tx, i) => keepIndices.has(i) && tx.needsCategory).length;
        const failedKept = keepIndices.size - unclassifiedKept;
        const reasons = [
          unclassifiedKept > 0 ? `${unclassifiedKept} still unclassified` : null,
          failedKept > 0 ? `${failedKept} failed` : null,
        ].filter(Boolean).join(', ');
        alert(
          `Imported ${data.imported} transaction(s)${associatedMsg}. ${keepIndices.size} row(s) kept in the ` +
          `preview (${reasons}) - classify/fix and import again when ready.`
        );
        setPreview((prev) => prev.filter((_, i) => keepIndices.has(i)));
        return;
      }

      alert(`Imported ${data.imported} transaction(s)${associatedMsg}`);
      setPreview([]);
      setFileName('');
      setFileHash('');
      setDateRange({});
      setDuplicateImport(null);
      setGapWarning(null);
      setUploadedFile(null);
      setAvailableColumns([]);
      setColumnMapping({});
      setShowColumnMapping(false);
    },
  });

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setFileName(file.name);
      setUploadedFile(file);
      previewMutation.mutate({ file });
    }
  };

  const applyColumnMapping = () => {
    if (uploadedFile) previewMutation.mutate({ file: uploadedFile, mapping: columnMapping });
  };

  // Downloads the still-unclassified rows as a CSV, using this app's own
  // export column names (date, amount, description, type, category,
  // subcategory, source) so it can be re-uploaded here later and have the
  // column mapping auto-detect correctly, same as any other re-import.
  const exportUnclassified = () => {
    const rows = preview.filter((tx) => tx.needsCategory);
    const escapeCsv = (value: string | number) => {
      const s = String(value ?? '');
      return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const header = ['date', 'amount', 'description', 'type', 'category', 'subcategory', 'source'];
    const lines = [header.join(',')];
    rows.forEach((tx) => {
      lines.push([
        tx.date, tx.amount, tx.description, tx.type, tx.category, tx.subcategory ?? '', tx.source_name ?? '',
      ].map(escapeCsv).join(','));
    });
    const blob = new Blob([lines.join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `unclassified_${fileName || 'transactions.csv'}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const saveColumnMappingMutation = useMutation({
    mutationFn: () => api.importSources.saveColumnMapping(sourceId as number, columnMapping),
    onSuccess: () => alert('Column mapping saved for this source - future imports will auto-apply it.'),
  });

  const toggleTransaction = (index: number) => {
    setPreview((prev) =>
      prev.map((tx, i) => (i === index ? { ...tx, selected: !tx.selected } : tx))
    );
  };

  const updatePreviewCategory = (index: number, category: string) => {
    setPreview((prev) => {
      const target = prev[index];
      return prev.map((tx, i) => {
        if (i === index) {
          return {
            ...tx,
            category,
            // Changing the category invalidates whatever subcategory was
            // set for the old one - clear it rather than silently
            // carrying over a value that may not belong to the new one.
            subcategory: '',
            needsCategory: category ? false : tx.needsCategory,
            // This is now a deliberate user choice, not an auto-guess -
            // drop the "predicted"/"best guess" badge.
            predicted: false,
            predictionConfidence: undefined,
          };
        }
        // Classifying one row applies the same choice to every other row
        // in this batch with the identical description - but only ones
        // that are still genuinely unset (needsCategory), never silently
        // overriding a row that already has its own category.
        if (category && tx.needsCategory && tx.type === target.type && tx.description === target.description) {
          return { ...tx, category, subcategory: '', needsCategory: false, predicted: false, predictionConfidence: undefined };
        }
        return tx;
      });
    });
  };

  const updatePreviewSubcategory = (index: number, subcategory: string) => {
    setPreview((prev) => {
      const target = prev[index];
      return prev.map((tx, i) => {
        if (i === index) return { ...tx, subcategory };
        // Same propagation as category, scoped to rows that also share the
        // same category (subcategories are category-specific) and don't
        // already have a subcategory of their own.
        if (
          subcategory &&
          !tx.subcategory &&
          tx.type === target.type &&
          tx.category === target.category &&
          tx.description === target.description
        ) {
          return { ...tx, subcategory };
        }
        return tx;
      });
    });
  };

  const updatePreviewType = (index: number, type: string) => {
    setPreview((prev) =>
      prev.map((tx, i) =>
        // The category/subcategory picked for the old type may not even
        // exist under the new one (categories are type-specific) - clear
        // both and flag for re-selection rather than silently carrying over
        // a mismatched pair.
        i === index
          ? { ...tx, type, category: '', subcategory: '', predicted: false, needsCategory: true }
          : tx
      )
    );
  };

  const updatePreviewDescription = (index: number, description: string) => {
    setPreview((prev) => prev.map((tx, i) => (i === index ? { ...tx, description } : tx)));
  };

  const updatePreviewAmount = (index: number, value: string) => {
    const amount = parseFloat(value);
    // Stored as an unsigned magnitude (direction comes from `type`) - the
    // backend rejects a negative amount outright, so normalize here too
    // rather than letting a manually-typed negative value reach confirm.
    setPreview((prev) =>
      prev.map((tx, i) => (i === index ? { ...tx, amount: Number.isNaN(amount) ? tx.amount : Math.abs(amount) } : tx))
    );
  };

  const updatePreviewDate = (index: number, date: string) => {
    setPreview((prev) => prev.map((tx, i) => (i === index ? { ...tx, date } : tx)));
  };

  // Distinct raw CSV Type values present in this preview, for the type filter
  // dropdown - e.g. a Chase export has "Sale" and "Payment".
  const previewTypeOptions = useMemo(() => {
    const types = Array.from(new Set(preview.map((tx) => tx.type))).filter(Boolean).sort();
    return [{ value: '', label: 'All Types' }, ...types.map((t) => ({ value: t, label: t }))];
  }, [preview]);

  // Rows matching the current search/type filter, paired with their real
  // index into `preview` (not the filtered array's own index) so toggling/
  // editing a filtered row still mutates the right element.
  const filteredPreview = useMemo(() => {
    const search = previewSearch.trim().toLowerCase();
    return preview
      .map((tx, idx) => ({ tx, idx }))
      .filter(({ tx }) => {
        if (previewTypeFilter && tx.type !== previewTypeFilter) return false;
        if (search && !tx.description.toLowerCase().includes(search)) return false;
        return true;
      });
  }, [preview, previewSearch, previewTypeFilter]);

  const hasActivePreviewFilter = !!previewSearch.trim() || !!previewTypeFilter;

  // Applies to whatever the filter currently shows - with no filter active,
  // filteredPreview is everything, so this doubles as "select/deselect all".
  const toggleFiltered = (selected: boolean) => {
    const filteredIndices = new Set(filteredPreview.map(({ idx }) => idx));
    setPreview((prev) => prev.map((tx, i) => (filteredIndices.has(i) ? { ...tx, selected } : tx)));
  };

  const selectedCount = preview.filter((tx) => tx.selected).length;
  // What Import will actually insert - unclassified rows are excluded from
  // the submission entirely (see importMutation), so the button's count
  // should match what will really happen, not the raw checkbox count.
  const classifiedSelectedCount = preview.filter((tx) => tx.selected && !tx.needsCategory).length;
  const duplicateCount = preview.filter((tx) => tx.is_duplicate).length;
  const possibleDuplicateCount = preview.filter((tx) => tx.possible_duplicate && !tx.is_duplicate).length;
  const paymentCount = preview.filter((tx) => tx.looksLikePayment && !tx.is_duplicate).length;
  const needsCategoryCount = preview.filter((tx) => tx.needsCategory).length;
  const needsSubcategoryCount = preview.filter(rowNeedsSubcategory).length;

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
                    cashbackRules={coverageCashbackRules[i]?.data ?? []}
                    cashbackEarned={coverageCashbackEarned[i]?.data}
                    expenseCategories={categoriesByType['Expense'] ?? []}
                    onAddRule={(category, rate) => saveCashbackRuleMutation.mutate({ sourceId: source.id, category, rate })}
                    onDeleteRule={(ruleId) => deleteCashbackRuleMutation.mutate({ ruleId, sourceId: source.id })}
                    addRulePending={saveCashbackRuleMutation.isPending}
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

          {/* Upload Section - collapses to a compact bar once a preview is
              loaded, so the preview table below gets the vertical space
              instead of competing with the full dropzone. */}
          <div className={`bg-gray-800 rounded-lg border border-gray-700 mb-6 ${preview.length === 0 ? 'p-8' : 'p-4'}`}>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              onChange={handleFileSelect}
              className="hidden"
            />
            {preview.length === 0 ? (
              <div className="text-center">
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
              </div>
            ) : (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-primary">
                  <FileText size={18} />
                  <span className="font-medium">{fileName}</span>
                  {dateRange.start && (
                    <span className="text-gray-400 text-sm">({dateRange.start} → {dateRange.end})</span>
                  )}
                </div>
                <Button variant="secondary" size="sm" onClick={() => fileInputRef.current?.click()}>
                  Choose Different File
                </Button>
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

          {/* Column Mapping - which actual CSV header fills each semantic
              role, auto-detected but always correctable. Collapsed by
              default since most imports auto-detect correctly. */}
          {availableColumns.length > 0 && (
            <div className="bg-gray-800 rounded-lg border border-gray-700 mb-6">
              <button
                className="w-full flex items-center justify-between p-4 text-left"
                onClick={() => setShowColumnMapping((v) => !v)}
              >
                <span className="font-semibold">Column Mapping</span>
                {showColumnMapping ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
              </button>
              {showColumnMapping && (
                <div className="p-4 pt-0">
                  <p className="text-sm text-gray-400 mb-3">
                    Which column in <strong>{fileName}</strong> fills each field below - auto-detected, but
                    correct any that guessed wrong and re-apply.
                  </p>
                  <div className="grid grid-cols-2 gap-3">
                    {COLUMN_ROLES.map((role) => (
                      <Select
                        key={role}
                        label={COLUMN_ROLE_LABELS[role]}
                        value={columnMapping[role] ?? ''}
                        onChange={(e) => setColumnMapping((prev) => ({ ...prev, [role]: e.target.value || null }))}
                        options={[
                          { value: '', label: '(none)' },
                          ...availableColumns.map((c) => ({ value: c, label: c })),
                        ]}
                      />
                    ))}
                  </div>
                  <div className="flex gap-2 mt-4">
                    <Button size="sm" onClick={applyColumnMapping} disabled={previewMutation.isPending}>
                      Apply Mapping
                    </Button>
                    {typeof sourceId === 'number' && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => saveColumnMappingMutation.mutate()}
                        disabled={saveColumnMappingMutation.isPending}
                      >
                        Save Mapping for This Source
                      </Button>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Export Section - hidden while reviewing a preview; it's not
              part of that workflow and only takes up space. */}
          {preview.length === 0 && (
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
          )}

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
                  {possibleDuplicateCount > 0 && (
                    <p className="text-sm text-orange-400 flex items-center gap-1">
                      <AlertTriangle size={16} />
                      {possibleDuplicateCount} row(s) match an existing transaction's amount and description on a
                      different date - left unchecked by default, but double-check before importing (could be a
                      legitimate recurring charge)
                    </p>
                  )}
                  {paymentCount > 0 && (
                    <p className="text-sm text-blue-400 flex items-center gap-1">
                      <AlertTriangle size={16} />
                      {paymentCount} row(s) look like a credit-card payment (e.g. "Payment Thank You") - left
                      unchecked by default
                    </p>
                  )}
                  {needsCategoryCount > 0 && (
                    <p className="text-sm text-red-400 flex items-center gap-1">
                      <AlertTriangle size={16} />
                      {needsCategoryCount} row(s) couldn't be matched to an existing category - importing will
                      skip them and leave them here so you can classify them later
                    </p>
                  )}
                  {needsSubcategoryCount > 0 && (
                    <p className="text-sm text-orange-400 flex items-center gap-1">
                      <AlertTriangle size={16} />
                      {needsSubcategoryCount} row(s) are missing a subcategory for their category
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  {needsCategoryCount > 0 && (
                    <Button variant="secondary" size="sm" onClick={exportUnclassified}>
                      Export Unclassified ({needsCategoryCount})
                    </Button>
                  )}
                  <Button variant="secondary" size="sm" onClick={() => toggleFiltered(true)}>
                    {hasActivePreviewFilter ? `Select Filtered (${filteredPreview.length})` : 'Select All'}
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => toggleFiltered(false)}>
                    {hasActivePreviewFilter ? `Deselect Filtered (${filteredPreview.length})` : 'Deselect All'}
                  </Button>
                </div>
              </div>

              <div className="p-4 border-b border-gray-700 flex gap-3 items-center">
                <Input
                  placeholder="Search description..."
                  value={previewSearch}
                  onChange={(e) => setPreviewSearch(e.target.value)}
                  className="max-w-xs"
                />
                <Select
                  value={previewTypeFilter}
                  onChange={(e) => setPreviewTypeFilter(e.target.value)}
                  options={previewTypeOptions}
                  className="max-w-[180px]"
                />
                {hasActivePreviewFilter && (
                  <span className="text-sm text-gray-400">
                    Showing {filteredPreview.length} of {preview.length}
                  </span>
                )}
              </div>

              <div className="max-h-[calc(100vh-200px)] overflow-auto">
                <table className="w-full">
                  <thead className="bg-gray-700 sticky top-0">
                    <tr>
                      <th className="text-left p-3 w-10"></th>
                      <th className="text-left p-3">Date</th>
                      <th className="text-left p-3">Description</th>
                      <th className="text-left p-3">Category</th>
                      <th className="text-left p-3">Subcategory</th>
                      <th className="text-left p-3">Type</th>
                      <th className="text-right p-3">Amount</th>
                      <th className="text-left p-3">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredPreview.map(({ tx, idx }) => (
                      <tr
                        key={idx}
                        className={`border-t border-gray-700 hover:bg-gray-700/50 ${
                          tx.is_duplicate
                            ? 'bg-yellow-900/20'
                            : tx.possible_duplicate
                            ? 'bg-orange-900/20'
                            : tx.looksLikePayment
                            ? 'bg-blue-900/20'
                            : tx.needsCategory
                            ? 'bg-red-900/20'
                            : ''
                        }`}
                      >
                        <td className="p-3">
                          <input
                            type="checkbox"
                            checked={tx.selected}
                            onChange={() => toggleTransaction(idx)}
                            className="rounded"
                          />
                        </td>
                        <td className="p-3">
                          <input
                            type="date"
                            value={tx.date}
                            onChange={(e) => updatePreviewDate(idx, e.target.value)}
                            className="bg-gray-700 border border-gray-600 rounded px-2 py-1 text-sm w-36"
                            title={tx.date ? undefined : "Couldn't parse this row's date from the CSV - pick one"}
                          />
                        </td>
                        <td className="p-3">
                          <input
                            type="text"
                            value={tx.description}
                            onChange={(e) => updatePreviewDescription(idx, e.target.value)}
                            className="bg-gray-700 border border-gray-600 rounded px-2 py-1 text-sm w-full min-w-[180px]"
                          />
                        </td>
                        <td className="p-3">
                          <div className="flex items-center gap-1">
                            <select
                              value={tx.category}
                              onChange={(e) => updatePreviewCategory(idx, e.target.value)}
                              className={`bg-gray-700 border rounded px-2 py-1 text-sm ${
                                tx.needsCategory
                                  ? 'border-red-500'
                                  : tx.predictionConfidence === 'fuzzy'
                                  ? 'border-amber-500'
                                  : tx.predicted
                                  ? 'border-primary/40'
                                  : 'border-gray-600'
                              }`}
                              title={
                                tx.needsCategory
                                  ? "No existing category matched this description - select one"
                                  : tx.predictionConfidence === 'fuzzy'
                                  ? 'Best-guess match based on a similarly-named merchant - verify closely'
                                  : tx.predicted
                                  ? 'Category guessed from similar past transactions - verify or correct it'
                                  : 'Category for this transaction - change it any time before importing'
                              }
                            >
                              {tx.needsCategory && <option value="">Select category...</option>}
                              {tx.category && !categoriesByType[tx.type]?.includes(tx.category) && (
                                <option value={tx.category}>{tx.category}</option>
                              )}
                              {(categoriesByType[tx.type] ?? []).map((c) => (
                                <option key={c} value={c}>{c}</option>
                              ))}
                            </select>
                            {tx.needsCategory ? (
                              <span className="text-red-400 text-xs" title="No matching category found">needs category</span>
                            ) : tx.predictionConfidence === 'fuzzy' ? (
                              <span className="text-amber-400 text-xs" title="Similarity-scored guess, not an exact merchant match">predicted (best guess)</span>
                            ) : tx.predicted ? (
                              <span className="text-primary text-xs" title="Auto-filled by category prediction">predicted</span>
                            ) : null}
                          </div>
                        </td>
                        <td className="p-3">
                          {tx.category ? (
                            <div className="flex items-center gap-1">
                              <select
                                value={tx.subcategory ?? ''}
                                onChange={(e) => updatePreviewSubcategory(idx, e.target.value)}
                                className={`bg-gray-700 border rounded px-2 py-1 text-sm ${
                                  rowNeedsSubcategory(tx) ? 'border-orange-500' : 'border-gray-600'
                                }`}
                                title={
                                  rowNeedsSubcategory(tx)
                                    ? 'No matching subcategory found - select one'
                                    : 'Subcategory for this category'
                                }
                              >
                                <option value="">{rowNeedsSubcategory(tx) ? 'Select subcategory...' : '(none)'}</option>
                                {tx.subcategory &&
                                  !(subcategoriesByPair[`${tx.type}|${tx.category}`] ?? []).includes(tx.subcategory) && (
                                    <option value={tx.subcategory}>{tx.subcategory}</option>
                                  )}
                                {(subcategoriesByPair[`${tx.type}|${tx.category}`] ?? []).map((s) => (
                                  <option key={s} value={s}>{s}</option>
                                ))}
                              </select>
                              {rowNeedsSubcategory(tx) && (
                                <span className="text-orange-400 text-xs" title="No matching subcategory found">needed</span>
                              )}
                            </div>
                          ) : (
                            <span className="text-gray-500 text-xs">-</span>
                          )}
                        </td>
                        <td className="p-3">
                          <select
                            value={tx.type}
                            onChange={(e) => updatePreviewType(idx, e.target.value)}
                            className="bg-gray-700 border border-gray-600 rounded px-2 py-1 text-sm"
                            title="Change the transaction type - clears category/subcategory since those are type-specific"
                          >
                            {PREVIEW_TRANSACTION_TYPES.map((t) => (
                              <option key={t} value={t}>{t}</option>
                            ))}
                          </select>
                        </td>
                        <td className="p-3 text-right">
                          <input
                            type="number"
                            step="0.01"
                            min="0"
                            value={tx.amount}
                            onChange={(e) => updatePreviewAmount(idx, e.target.value)}
                            className="bg-gray-700 border border-gray-600 rounded px-2 py-1 text-sm text-right w-24"
                          />
                        </td>
                        <td className="p-3">
                          {tx.is_duplicate ? (
                            <span className="text-yellow-400 text-sm flex items-center gap-1">
                              <AlertTriangle size={14} />
                              Duplicate
                            </span>
                          ) : tx.possible_duplicate ? (
                            <span className="text-orange-400 text-sm flex items-center gap-1" title="Same amount and description already exist in your transactions, on a different date">
                              <AlertTriangle size={14} />
                              Possible Duplicate
                            </span>
                          ) : tx.looksLikePayment ? (
                            <span className="text-blue-400 text-sm flex items-center gap-1">
                              <AlertTriangle size={14} />
                              Payment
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
                      setUploadedFile(null);
                      setAvailableColumns([]);
                      setColumnMapping({});
                      setShowColumnMapping(false);
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    variant="success"
                    onClick={() => {
                      // Only rows that will actually be sent (classified -
                      // unclassified ones are excluded entirely, see
                      // importMutation) need a valid date here.
                      const badDateDescriptions = preview
                        .filter((tx) => !tx.needsCategory && !isValidPreviewDate(tx.date))
                        .map((tx) => tx.description);
                      if (badDateDescriptions.length > 0) {
                        alert(
                          `${badDateDescriptions.length} row(s) have an invalid date and would fail the entire ` +
                          `import, not just themselves - fix these first:\n\n${badDateDescriptions.slice(0, 10).join('\n')}` +
                          (badDateDescriptions.length > 10 ? `\n...and ${badDateDescriptions.length - 10} more` : '')
                        );
                        return;
                      }
                      importMutation.mutate();
                    }}
                    disabled={preview.length === 0 || importMutation.isPending}
                  >
                    {importMutation.isPending ? 'Importing...' : `Import ${classifiedSelectedCount} Transactions`}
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
