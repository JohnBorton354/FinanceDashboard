import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Check, AlertCircle, Rocket, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import { logger } from '../utils/logger';

interface LoadingScreenProps {
  onLaunch: () => void;
}

interface LoadingTask {
  name: string;
  key: string;
  status: 'pending' | 'loading' | 'success' | 'error';
  count?: number;
}

function SpinningLoader({ size = 120 }: { size?: number }) {
  return (
    <div className="relative" style={{ width: size, height: size }}>
      {/* Outer ring */}
      <svg className="absolute inset-0 animate-spin" style={{ animationDuration: '3s' }} viewBox="0 0 100 100">
        <circle
          cx="50"
          cy="50"
          r="45"
          fill="none"
          stroke="url(#gradient1)"
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray="180 270"
        />
        <defs>
          <linearGradient id="gradient1" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#3b82f6" />
            <stop offset="100%" stopColor="#8b5cf6" />
          </linearGradient>
        </defs>
      </svg>

      {/* Middle ring - counter rotation */}
      <svg className="absolute inset-0 animate-spin" style={{ animationDuration: '2s', animationDirection: 'reverse' }} viewBox="0 0 100 100">
        <circle
          cx="50"
          cy="50"
          r="35"
          fill="none"
          stroke="url(#gradient2)"
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray="120 200"
        />
        <defs>
          <linearGradient id="gradient2" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#06b6d4" />
            <stop offset="100%" stopColor="#3b82f6" />
          </linearGradient>
        </defs>
      </svg>

      {/* Inner ring */}
      <svg className="absolute inset-0 animate-spin" style={{ animationDuration: '1.5s' }} viewBox="0 0 100 100">
        <circle
          cx="50"
          cy="50"
          r="25"
          fill="none"
          stroke="url(#gradient3)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeDasharray="60 100"
        />
        <defs>
          <linearGradient id="gradient3" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#10b981" />
            <stop offset="100%" stopColor="#06b6d4" />
          </linearGradient>
        </defs>
      </svg>

      {/* Center pulsing dot */}
      <div className="absolute inset-0 flex items-center justify-center">
        <div className="w-4 h-4 bg-primary rounded-full animate-pulse" />
      </div>
    </div>
  );
}

export function LoadingScreen({ onLaunch }: LoadingScreenProps) {
  const [tasks, setTasks] = useState<LoadingTask[]>([
    { name: 'Connecting to database', key: 'summary', status: 'pending' },
    { name: 'Loading transactions', key: 'transactions', status: 'pending' },
    { name: 'Loading savings accounts', key: 'savings', status: 'pending' },
    { name: 'Loading investments', key: 'investments', status: 'pending' },
    { name: 'Loading loans', key: 'loans', status: 'pending' },
    { name: 'Loading assets', key: 'assets', status: 'pending' },
    { name: 'Loading subscriptions', key: 'subscriptions', status: 'pending' },
    { name: 'Loading budgets & categories', key: 'budgets', status: 'pending' },
    { name: 'Loading profile', key: 'profile', status: 'pending' },
    { name: 'Loading cached stock data', key: 'stocks', status: 'pending' },
    { name: 'Loading cached crypto data', key: 'crypto', status: 'pending' },
  ]);

  const [currentTask, setCurrentTask] = useState('Initializing...');

  const updateTask = (key: string, status: LoadingTask['status'], count?: number) => {
    setTasks(prev => prev.map(t =>
      t.key === key ? { ...t, status, count } : t
    ));
  };

  // Prefetch all data with keys that match what pages use
  const summary = useQuery({
    queryKey: ['dashboard-summary', {}],
    queryFn: async () => {
      logger.info('Fetching dashboard summary...');
      const result = await api.dashboard.summary();
      logger.info('Dashboard summary loaded', result);
      return result;
    },
    staleTime: 10 * 60 * 1000, // Keep fresh for 10 minutes
    retry: 2,
  });

  const transactions = useQuery({
    queryKey: ['transactions', {}],
    queryFn: () => api.transactions.list({}),
    staleTime: 10 * 60 * 1000,
  });

  const savings = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
    staleTime: 10 * 60 * 1000,
  });

  const pinnedAccounts = useQuery({
    queryKey: ['pinned-accounts'],
    queryFn: () => api.savingsAccounts.pinned(),
    staleTime: 10 * 60 * 1000,
  });

  const holdings = useQuery({
    queryKey: ['stock-holdings', null],
    queryFn: () => api.stockHoldings.list(),
    staleTime: 10 * 60 * 1000,
  });

  const cryptoHoldings = useQuery({
    queryKey: ['crypto-holdings', null],
    queryFn: () => api.cryptoHoldings.list(),
    staleTime: 10 * 60 * 1000,
  });

  const portfolios = useQuery({
    queryKey: ['portfolios'],
    queryFn: () => api.portfolios.list(),
    staleTime: 10 * 60 * 1000,
  });

  const loans = useQuery({
    queryKey: ['loans'],
    queryFn: () => api.loans.list(),
    staleTime: 10 * 60 * 1000,
  });

  const assets = useQuery({
    queryKey: ['assets'],
    queryFn: () => api.assets.list(),
    staleTime: 10 * 60 * 1000,
  });

  const subscriptions = useQuery({
    queryKey: ['subscriptions'],
    queryFn: () => api.subscriptions.list(),
    staleTime: 10 * 60 * 1000,
  });

  const budgets = useQuery({
    queryKey: ['budgets'],
    queryFn: () => api.budgets.list(),
    staleTime: 10 * 60 * 1000,
  });

  const expenseCategories = useQuery({
    queryKey: ['categories', 'Expense'],
    queryFn: () => api.categories.list('Expense'),
    staleTime: 10 * 60 * 1000,
  });

  const incomeCategories = useQuery({
    queryKey: ['categories', 'Income'],
    queryFn: () => api.categories.list('Income'),
    staleTime: 10 * 60 * 1000,
  });

  const profile = useQuery({
    queryKey: ['profile'],
    queryFn: () => api.profile.get(),
    staleTime: 10 * 60 * 1000,
  });

  // Cached stock data - only load if not disabled in profile
  const cachedStocks = useQuery({
    queryKey: ['cached-stocks'],
    queryFn: () => api.stocks.cached(),
    staleTime: 10 * 60 * 1000,
    enabled: !profile.data?.disable_stock_discovery,
  });

  // Cached crypto data - only load if not disabled in profile
  const cachedCrypto = useQuery({
    queryKey: ['cached-crypto'],
    queryFn: () => api.crypto.cached(),
    staleTime: 10 * 60 * 1000,
    enabled: !profile.data?.disable_crypto_discovery,
  });

  // Update task statuses and current task text
  useEffect(() => {
    if (summary.isLoading) setCurrentTask('Connecting to database...');
    updateTask('summary', summary.isLoading ? 'loading' : summary.isError ? 'error' : summary.isSuccess ? 'success' : 'pending');
  }, [summary.isLoading, summary.isError, summary.isSuccess]);

  useEffect(() => {
    if (transactions.isLoading) setCurrentTask('Loading transactions...');
    updateTask('transactions', transactions.isLoading ? 'loading' : transactions.isError ? 'error' : transactions.isSuccess ? 'success' : 'pending', transactions.data?.length);
  }, [transactions.isLoading, transactions.isError, transactions.isSuccess, transactions.data]);

  useEffect(() => {
    if (savings.isLoading) setCurrentTask('Loading savings accounts...');
    const isLoading = savings.isLoading || pinnedAccounts.isLoading;
    const isError = savings.isError || pinnedAccounts.isError;
    const isSuccess = savings.isSuccess && pinnedAccounts.isSuccess;
    const totalAccounts = (savings.data?.length || 0) + (pinnedAccounts.data?.length || 0);
    updateTask('savings', isLoading ? 'loading' : isError ? 'error' : isSuccess ? 'success' : 'pending', totalAccounts);
  }, [savings.isLoading, savings.isError, savings.isSuccess, savings.data, pinnedAccounts.isLoading, pinnedAccounts.isError, pinnedAccounts.isSuccess, pinnedAccounts.data]);

  useEffect(() => {
    if (holdings.isLoading || cryptoHoldings.isLoading || portfolios.isLoading) setCurrentTask('Loading investments...');
    const isLoading = holdings.isLoading || cryptoHoldings.isLoading || portfolios.isLoading;
    const isError = holdings.isError || cryptoHoldings.isError || portfolios.isError;
    const isSuccess = holdings.isSuccess && cryptoHoldings.isSuccess && portfolios.isSuccess;
    const totalHoldings = (holdings.data?.length || 0) + (cryptoHoldings.data?.length || 0);
    updateTask('investments', isLoading ? 'loading' : isError ? 'error' : isSuccess ? 'success' : 'pending', totalHoldings);
  }, [holdings.isLoading, holdings.isError, holdings.isSuccess, holdings.data, cryptoHoldings.isLoading, cryptoHoldings.isError, cryptoHoldings.isSuccess, cryptoHoldings.data, portfolios.isLoading, portfolios.isError, portfolios.isSuccess]);

  useEffect(() => {
    if (loans.isLoading) setCurrentTask('Loading loans...');
    updateTask('loans', loans.isLoading ? 'loading' : loans.isError ? 'error' : loans.isSuccess ? 'success' : 'pending', loans.data?.length);
  }, [loans.isLoading, loans.isError, loans.isSuccess, loans.data]);

  useEffect(() => {
    if (assets.isLoading) setCurrentTask('Loading assets...');
    updateTask('assets', assets.isLoading ? 'loading' : assets.isError ? 'error' : assets.isSuccess ? 'success' : 'pending', assets.data?.length);
  }, [assets.isLoading, assets.isError, assets.isSuccess, assets.data]);

  useEffect(() => {
    if (subscriptions.isLoading) setCurrentTask('Loading subscriptions...');
    updateTask('subscriptions', subscriptions.isLoading ? 'loading' : subscriptions.isError ? 'error' : subscriptions.isSuccess ? 'success' : 'pending', subscriptions.data?.length);
  }, [subscriptions.isLoading, subscriptions.isError, subscriptions.isSuccess, subscriptions.data]);

  useEffect(() => {
    if (budgets.isLoading || expenseCategories.isLoading || incomeCategories.isLoading) setCurrentTask('Loading budgets & categories...');
    const isLoading = budgets.isLoading || expenseCategories.isLoading || incomeCategories.isLoading;
    const isError = budgets.isError || expenseCategories.isError || incomeCategories.isError;
    const isSuccess = budgets.isSuccess && expenseCategories.isSuccess && incomeCategories.isSuccess;
    updateTask('budgets', isLoading ? 'loading' : isError ? 'error' : isSuccess ? 'success' : 'pending', budgets.data?.length);
  }, [budgets.isLoading, budgets.isError, budgets.isSuccess, budgets.data, expenseCategories.isLoading, expenseCategories.isError, expenseCategories.isSuccess, incomeCategories.isLoading, incomeCategories.isError, incomeCategories.isSuccess]);

  useEffect(() => {
    if (profile.isLoading) setCurrentTask('Loading profile...');
    updateTask('profile', profile.isLoading ? 'loading' : profile.isError ? 'error' : profile.isSuccess ? 'success' : 'pending');
  }, [profile.isLoading, profile.isError, profile.isSuccess]);

  useEffect(() => {
    // Skip if stock discovery is disabled
    if (profile.data?.disable_stock_discovery) {
      updateTask('stocks', 'success');
      return;
    }
    if (cachedStocks.isLoading) setCurrentTask('Loading cached stock data...');
    updateTask('stocks', cachedStocks.isLoading ? 'loading' : cachedStocks.isError ? 'error' : cachedStocks.isSuccess ? 'success' : 'pending', cachedStocks.data?.length);
  }, [cachedStocks.isLoading, cachedStocks.isError, cachedStocks.isSuccess, cachedStocks.data, profile.data?.disable_stock_discovery]);

  useEffect(() => {
    // Skip if crypto discovery is disabled
    if (profile.data?.disable_crypto_discovery) {
      updateTask('crypto', 'success');
      return;
    }
    if (cachedCrypto.isLoading) setCurrentTask('Loading cached crypto data...');
    updateTask('crypto', cachedCrypto.isLoading ? 'loading' : cachedCrypto.isError ? 'error' : cachedCrypto.isSuccess ? 'success' : 'pending', cachedCrypto.data?.length);
  }, [cachedCrypto.isLoading, cachedCrypto.isError, cachedCrypto.isSuccess, cachedCrypto.data, profile.data?.disable_crypto_discovery]);

  const allComplete = tasks.every(t => t.status === 'success' || t.status === 'error');
  const successCount = tasks.filter(t => t.status === 'success').length;
  const errorCount = tasks.filter(t => t.status === 'error').length;
  const progress = (successCount / tasks.length) * 100;

  useEffect(() => {
    if (allComplete) {
      if (errorCount > 0) {
        setCurrentTask(`${errorCount} task(s) failed - check backend connection`);
        logger.error(`Loading completed with ${errorCount} errors`, tasks.filter(t => t.status === 'error'));
      } else {
        setCurrentTask('Ready to launch!');
        logger.info('All data loaded successfully');
      }
    }
  }, [allComplete, errorCount, tasks]);

  const handleRetry = () => {
    logger.info('Retrying failed requests...');
    window.location.reload();
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 via-slate-800 to-gray-900 flex items-center justify-center overflow-hidden">
      {/* Animated background */}
      <div className="absolute inset-0">
        {/* Floating orbs */}
        <div className="absolute top-1/4 left-1/4 w-64 h-64 bg-blue-500/10 rounded-full blur-3xl animate-pulse" style={{ animationDuration: '4s' }} />
        <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl animate-pulse" style={{ animationDuration: '5s', animationDelay: '1s' }} />
        <div className="absolute top-1/2 right-1/3 w-48 h-48 bg-cyan-500/10 rounded-full blur-3xl animate-pulse" style={{ animationDuration: '3s', animationDelay: '0.5s' }} />

        {/* Grid lines */}
        <div
          className="absolute inset-0 opacity-10"
          style={{
            backgroundImage: `
              linear-gradient(to right, #3b82f6 1px, transparent 1px),
              linear-gradient(to bottom, #3b82f6 1px, transparent 1px)
            `,
            backgroundSize: '60px 60px',
          }}
        />
      </div>

      {/* Main content */}
      <div className="relative z-10 flex flex-col items-center">
        {/* Spinning loader */}
        <div className="mb-8">
          <SpinningLoader size={140} />
        </div>

        {/* Title */}
        <h1 className="text-4xl font-bold mb-2 bg-gradient-to-r from-blue-400 via-cyan-400 to-purple-400 bg-clip-text text-transparent">
          Finance Dashboard
        </h1>

        {/* Current task */}
        <p className="text-gray-400 mb-8 h-6 transition-all duration-300">
          {currentTask}
        </p>

        {/* Progress section */}
        <div className="w-96 bg-gray-800/80 backdrop-blur-lg rounded-2xl p-6 border border-gray-700/50 shadow-2xl">
          {/* Progress bar */}
          <div className="mb-4">
            <div className="flex justify-between text-sm mb-2">
              <span className="text-gray-400">Loading data</span>
              <span className="text-gray-300 font-medium">{Math.round(progress)}%</span>
            </div>
            <div className="h-3 bg-gray-700 rounded-full overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-500 ease-out relative overflow-hidden"
                style={{
                  width: `${progress}%`,
                  background: 'linear-gradient(90deg, #3b82f6, #8b5cf6, #06b6d4)',
                }}
              >
                {/* Shimmer effect */}
                <div
                  className="absolute inset-0 animate-shimmer"
                  style={{
                    background: 'linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent)',
                    backgroundSize: '200% 100%',
                  }}
                />
              </div>
            </div>
          </div>

          {/* Task list */}
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {tasks.map((task) => (
              <div
                key={task.key}
                className={`flex items-center justify-between p-2 rounded-lg transition-all duration-300 ${
                  task.status === 'success' ? 'bg-green-900/30' :
                  task.status === 'error' ? 'bg-red-900/30' :
                  task.status === 'loading' ? 'bg-blue-900/30' :
                  'bg-gray-700/20'
                }`}
              >
                <div className="flex items-center gap-3">
                  {/* Status indicator */}
                  <div className="w-5 h-5 flex items-center justify-center">
                    {task.status === 'loading' && (
                      <div className="w-4 h-4 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
                    )}
                    {task.status === 'success' && (
                      <Check size={16} className="text-green-400" />
                    )}
                    {task.status === 'error' && (
                      <AlertCircle size={16} className="text-red-400" />
                    )}
                    {task.status === 'pending' && (
                      <div className="w-3 h-3 rounded-full border-2 border-gray-600" />
                    )}
                  </div>
                  <span className={`text-sm ${task.status === 'loading' ? 'text-white' : 'text-gray-400'}`}>
                    {task.name}
                  </span>
                </div>
                {task.count !== undefined && task.status === 'success' && (
                  <span className="text-xs text-gray-500 bg-gray-700/50 px-2 py-0.5 rounded">
                    {task.count}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Launch button or error state */}
        {allComplete && errorCount > 0 ? (
          <div className="mt-8 flex flex-col items-center gap-4">
            <div className="text-red-400 text-sm text-center px-8 max-w-md">
              Some data failed to load. The backend server may not be running.
              <br />
              <code className="text-xs text-gray-500 mt-2 block">cd api && uvicorn main:app --reload</code>
            </div>
            <div className="flex gap-4">
              <button
                onClick={handleRetry}
                className="px-6 py-3 rounded-xl font-semibold transition-all duration-300 flex items-center gap-2 bg-gray-700 hover:bg-gray-600 text-white"
              >
                <RefreshCw size={20} />
                Retry
              </button>
              <button
                onClick={onLaunch}
                className="px-6 py-3 rounded-xl font-semibold transition-all duration-300 flex items-center gap-2 bg-yellow-600 hover:bg-yellow-500 text-white"
              >
                <Rocket size={20} />
                Continue Anyway
              </button>
            </div>
          </div>
        ) : (
          <button
            onClick={onLaunch}
            disabled={!allComplete}
            className={`mt-8 px-8 py-4 rounded-xl font-semibold text-lg transition-all duration-300 flex items-center gap-3 ${
              allComplete
                ? 'bg-gradient-to-r from-blue-500 to-purple-500 hover:from-blue-400 hover:to-purple-400 text-white shadow-lg shadow-blue-500/30 hover:shadow-blue-500/50 transform hover:scale-105 hover:-translate-y-1'
                : 'bg-gray-700 text-gray-500 cursor-not-allowed'
            }`}
          >
            <Rocket size={24} className={allComplete ? 'animate-bounce' : ''} />
            {allComplete ? 'Launch Dashboard' : 'Loading...'}
          </button>
        )}

        {/* Version */}
        <p className="text-gray-600 text-xs mt-6">
          Finance Dashboard v2.0
        </p>
      </div>

      {/* CSS for shimmer animation */}
      <style>{`
        @keyframes shimmer {
          0% { background-position: -200% 0; }
          100% { background-position: 200% 0; }
        }
        .animate-shimmer {
          animation: shimmer 2s infinite linear;
        }
      `}</style>
    </div>
  );
}
