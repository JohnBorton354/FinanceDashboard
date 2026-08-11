import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';

export default function Categories() {
  const { data: expenseCategories } = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
  });

  const { data: incomeCategories } = useQuery({
    queryKey: ['categories', 'Income'],
    queryFn: () => api.categories.list('Income'),
  });

  const { data: contributionCategories } = useQuery({
    queryKey: ['categories', 'Contribution'],
    queryFn: () => api.categories.list('Contribution'),
  });

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-6">Transaction Categories</h1>

      <div className="grid grid-cols-3 gap-6">
        {/* Expense Categories */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <div className="p-4 border-b border-gray-700">
            <h2 className="text-lg font-semibold text-red-400">Expense Categories</h2>
          </div>
          <div className="p-4">
            <ul className="space-y-2">
              {expenseCategories?.categories?.map((category) => (
                <li
                  key={category}
                  className="flex items-center gap-2 p-2 rounded bg-gray-700/50"
                >
                  <span className="w-2 h-2 rounded-full bg-red-400"></span>
                  <span>{category}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Income Categories */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <div className="p-4 border-b border-gray-700">
            <h2 className="text-lg font-semibold text-green-400">Income Categories</h2>
          </div>
          <div className="p-4">
            <ul className="space-y-2">
              {incomeCategories?.categories?.map((category) => (
                <li
                  key={category}
                  className="flex items-center gap-2 p-2 rounded bg-gray-700/50"
                >
                  <span className="w-2 h-2 rounded-full bg-green-400"></span>
                  <span>{category}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Contribution Categories */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <div className="p-4 border-b border-gray-700">
            <h2 className="text-lg font-semibold text-blue-400">Contribution Categories</h2>
          </div>
          <div className="p-4">
            <ul className="space-y-2">
              {contributionCategories?.categories?.map((category) => (
                <li
                  key={category}
                  className="flex items-center gap-2 p-2 rounded bg-gray-700/50"
                >
                  <span className="w-2 h-2 rounded-full bg-blue-400"></span>
                  <span>{category}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      <div className="mt-6 bg-gray-800 rounded-lg p-4 border border-gray-700">
        <h3 className="font-semibold mb-2">About Categories</h3>
        <p className="text-gray-400 text-sm">
          Categories are predefined in the application to ensure consistency in transaction tracking.
          Expense categories cover common spending areas, Income categories track revenue sources,
          and Contribution categories are used for savings and investment contributions.
        </p>
      </div>
    </div>
  );
}
