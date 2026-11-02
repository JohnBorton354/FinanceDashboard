import { useState, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Save, Cake } from 'lucide-react';
import { api } from '../api/client';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import type { Profile as ProfileType } from '../types';
import { parseLocalDate } from '../utils/date';

const FILING_STATUSES = [
  { value: 'Single', label: 'Single' },
  { value: 'Married Filing Jointly', label: 'Married Filing Jointly' },
  { value: 'Married Filing Separately', label: 'Married Filing Separately' },
  { value: 'Head of Household', label: 'Head of Household' },
];

const US_STATES = [
  '', 'Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado',
  'Connecticut', 'Delaware', 'Florida', 'Georgia', 'Hawaii', 'Idaho',
  'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana',
  'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota',
  'Mississippi', 'Missouri', 'Montana', 'Nebraska', 'Nevada',
  'New Hampshire', 'New Jersey', 'New Mexico', 'New York',
  'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon',
  'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota',
  'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia', 'Washington',
  'West Virginia', 'Wisconsin', 'Wyoming', 'District of Columbia',
];

function calculateAge(birthday: string): { age: number; nextBirthday: number } | null {
  if (!birthday) return null;
  const birth = parseLocalDate(birthday);
  const today = new Date();

  let age = today.getFullYear() - birth.getFullYear();
  const monthDiff = today.getMonth() - birth.getMonth();

  if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < birth.getDate())) {
    age--;
  }

  // Calculate days until next birthday
  const nextBirthday = new Date(today.getFullYear(), birth.getMonth(), birth.getDate());
  if (nextBirthday < today) {
    nextBirthday.setFullYear(nextBirthday.getFullYear() + 1);
  }
  const daysUntil = Math.ceil((nextBirthday.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));

  return { age, nextBirthday: daysUntil };
}

export default function Profile() {
  const queryClient = useQueryClient();
  const [saved, setSaved] = useState(false);
  const [birthday, setBirthday] = useState<string>('');

  const { data: profile, isLoading } = useQuery({
    queryKey: ['profile'],
    queryFn: () => api.profile.get(),
  });

  const { data: savingsAccounts } = useQuery({
    queryKey: ['savings-accounts'],
    queryFn: () => api.savingsAccounts.list(),
  });

  // Set birthday from profile when loaded
  useState(() => {
    if (profile?.birthday) {
      setBirthday(profile.birthday);
    }
  });

  const ageInfo = useMemo(() => {
    return calculateAge(birthday || profile?.birthday || '');
  }, [birthday, profile?.birthday]);

  const updateMutation = useMutation({
    mutationFn: (data: ProfileType) => api.profile.update(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['profile'] });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    },
  });

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);

    updateMutation.mutate({
      name: formData.get('name') as string || undefined,
      email: formData.get('email') as string || undefined,
      birthday: formData.get('birthday') as string || undefined,
      filing_status: formData.get('filing_status') as string || undefined,
      state: formData.get('state') as string || undefined,
      retirement_age: parseInt(formData.get('retirement_age') as string) || undefined,
      current_age: ageInfo?.age || parseInt(formData.get('current_age') as string) || undefined,
      emergency_fund_months: formData.get('emergency_fund_months') as string || undefined,
      emergency_fund_account: formData.get('emergency_fund_account') as string || undefined,
    });
  };

  if (isLoading) {
    return (
      <div className="p-6 flex items-center justify-center">
        <div className="text-gray-400">Loading...</div>
      </div>
    );
  }

  const retirementAge = profile?.retirement_age || 65;
  const currentAge = ageInfo?.age || profile?.current_age || 0;
  const yearsToRetirement = Math.max(0, retirementAge - currentAge);

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">Profile Settings</h1>
        {saved && (
          <span className="text-green-400 animate-pulse">Settings saved!</span>
        )}
      </div>

      <form onSubmit={handleSubmit} className="max-w-2xl space-y-6">
        {/* Personal Information */}
        <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Personal Information</h2>
          <div className="grid grid-cols-2 gap-4">
            <Input
              name="name"
              label="Name"
              defaultValue={profile?.name}
            />
            <Input
              name="email"
              type="email"
              label="Email"
              defaultValue={profile?.email}
            />
            <div>
              <Input
                name="birthday"
                type="date"
                label="Birthday"
                defaultValue={profile?.birthday}
                onChange={(e) => setBirthday(e.target.value)}
              />
            </div>
            <Select
              name="state"
              label="State"
              defaultValue={profile?.state}
              options={US_STATES.map(s => ({ value: s, label: s || 'Select state' }))}
            />
          </div>

          {/* Age Display */}
          {ageInfo && (
            <div className="mt-4 p-4 bg-gray-700/50 rounded-lg">
              <div className="flex items-center gap-4">
                <div className="flex items-center gap-2">
                  <Cake className="text-primary" size={24} />
                  <div>
                    <div className="text-2xl font-bold">{ageInfo.age} years old</div>
                    <div className="text-sm text-gray-400">
                      {ageInfo.nextBirthday === 0
                        ? "Happy Birthday!"
                        : `${ageInfo.nextBirthday} days until next birthday`}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Hidden field for current_age to be calculated from birthday */}
          <input type="hidden" name="current_age" value={ageInfo?.age || profile?.current_age || ''} />
        </div>

        {/* Tax Information */}
        <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Tax Information</h2>
          <div className="grid grid-cols-2 gap-4">
            <Select
              name="filing_status"
              label="Filing Status"
              defaultValue={profile?.filing_status}
              options={[{ value: '', label: 'Select status' }, ...FILING_STATUSES]}
            />
          </div>
        </div>

        {/* Retirement Planning */}
        <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Retirement Planning</h2>
          <div className="grid grid-cols-2 gap-4">
            <Input
              name="retirement_age"
              type="number"
              label="Target Retirement Age"
              defaultValue={profile?.retirement_age || 65}
            />
            <div className="flex items-center">
              <div className="p-4 bg-gray-700/50 rounded-lg w-full">
                <div className="text-sm text-gray-400">Years to Retirement</div>
                <div className="text-2xl font-bold text-primary">{yearsToRetirement} years</div>
                {currentAge > 0 && (
                  <div className="text-sm text-gray-400">
                    Based on current age of {currentAge}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Emergency Fund Settings */}
        <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <h2 className="text-lg font-semibold mb-4">Emergency Fund</h2>
          <div className="grid grid-cols-2 gap-4">
            <Input
              name="emergency_fund_months"
              type="number"
              label="Target Months of Expenses"
              defaultValue={profile?.emergency_fund_months}
            />
            <Select
              name="emergency_fund_account"
              label="Emergency Fund Account"
              defaultValue={profile?.emergency_fund_account}
              options={[
                { value: '', label: 'Select account' },
                ...(savingsAccounts || []).map(acc => ({
                  value: acc.name,
                  label: acc.name,
                })),
              ]}
            />
          </div>
        </div>

        <div className="flex justify-end">
          <Button type="submit" disabled={updateMutation.isPending}>
            <Save size={20} className="mr-2" />
            {updateMutation.isPending ? 'Saving...' : 'Save Settings'}
          </Button>
        </div>
      </form>
    </div>
  );
}
