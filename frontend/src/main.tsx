import React from 'react';
import ReactDOM from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App';
import './index.css';
import { logger } from './utils/logger';

logger.info('Finance Dashboard starting...');

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000, // 5 minutes - data stays fresh
      gcTime: 30 * 60 * 1000, // 30 minutes - keep in cache
      retry: 1,
      refetchOnWindowFocus: false, // Don't refetch when window regains focus
      throwOnError: false,
    },
    mutations: {
      onError: (error) => {
        logger.error('Mutation error', error);
      },
    },
  },
});

queryClient.getQueryCache().subscribe((event) => {
  if (event.type === 'updated' && event.query.state.status === 'error') {
    logger.error(`Query failed: ${JSON.stringify(event.query.queryKey)}`, event.query.state.error);
  }
});

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>
);
