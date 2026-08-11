import { useState, useRef } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Upload, FileText, Check, AlertTriangle } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';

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

export default function Import() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<PreviewTransaction[]>([]);
  const [fileName, setFileName] = useState<string>('');

  const previewMutation = useMutation({
    mutationFn: (file: File) => api.import.preview(file),
    onSuccess: (data) => {
      setPreview(
        data.transactions.map((tx: Omit<PreviewTransaction, 'selected'>) => ({
          ...tx,
          selected: !tx.is_duplicate,
        }))
      );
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
      return api.import.confirm(selected);
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['transactions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      alert(`Imported ${data.imported} transaction(s)`);
      setPreview([]);
      setFileName('');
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
