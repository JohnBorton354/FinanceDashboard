import type { SavingsAccount } from '../types';
import { ProgressBar } from './ProgressBar';

function formatMoney(amount: number): string {
  return `$${amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

interface TrackedAccountCardProps {
  account: SavingsAccount;
}

export function TrackedAccountCard({ account }: TrackedAccountCardProps) {
  const progress = account.goal_amount
    ? Math.min((account.balance / account.goal_amount) * 100, 100)
    : null;

  return (
    <div className="border border-gray-700 rounded-lg p-4">
      <div className="flex justify-between items-start mb-2">
        <div>
          <h3 className="font-semibold">{account.name}</h3>
          {account.account_type && (
            <span className="text-sm text-gray-400">{account.account_type}</span>
          )}
        </div>
        <div className="text-xl font-bold">{formatMoney(account.balance)}</div>
      </div>

      {progress !== null && account.goal_amount && (
        <div className="mt-3">
          <ProgressBar
            value={progress}
            color={progress >= 100 ? 'success' : 'primary'}
          />
          <div className="text-sm text-gray-400 mt-1">
            {progress >= 100 ? (
              <span className="text-green-400">Goal reached!</span>
            ) : (
              <span>
                {formatMoney(account.goal_amount - account.balance)} to go
                ({progress.toFixed(0)}% of {formatMoney(account.goal_amount)})
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
