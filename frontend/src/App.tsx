import { useState } from 'react';
import { BrowserRouter, Routes, Route, NavLink, useLocation, useNavigate } from 'react-router-dom';
import type { LucideIcon } from 'lucide-react';
import {
  Home,
  PiggyBank,
  TrendingUp,
  Receipt,
  LineChart,
  Calculator,
  User,
  Package,
  Wallet,
  Database,
  CreditCard,
} from 'lucide-react';
import { LoadingScreen } from './components/LoadingScreen';
import Dashboard from './pages/Dashboard';
import Transactions from './pages/Transactions';
import AccountActivity from './pages/AccountActivity';
import Spending from './pages/Spending';
import Savings from './pages/Savings';
import Investments from './pages/Investments';
import Loans from './pages/Loans';
import Subscriptions from './pages/Subscriptions';
import Budgets from './pages/Budgets';
import Import from './pages/Import';
import Forecast from './pages/Forecast';
import Taxes from './pages/Taxes';
import Assets from './pages/Assets';
import Profile from './pages/Profile';
import Categories from './pages/Categories';
import CreditCards from './pages/CreditCards';

interface NavSection {
  id: string;
  label: string;
  icon: LucideIcon;
  tabs: {
    path: string;
    label: string;
  }[];
}

const navSections: NavSection[] = [
  {
    id: 'home',
    label: 'Home',
    icon: Home,
    tabs: [
      { path: '/', label: 'Overview' },
      { path: '/transactions', label: 'Transactions' },
      { path: '/account-activity', label: 'Account Activity' },
      { path: '/spending', label: 'Spending' },
      { path: '/budgets', label: 'Budgets' },
    ],
  },
  {
    id: 'investments',
    label: 'Investments',
    icon: TrendingUp,
    tabs: [
      { path: '/investments', label: 'Portfolio' },
    ],
  },
  {
    id: 'savings',
    label: 'Savings',
    icon: PiggyBank,
    tabs: [
      { path: '/savings', label: 'Accounts' },
    ],
  },
  {
    id: 'assets',
    label: 'Assets',
    icon: Package,
    tabs: [
      { path: '/assets', label: 'Property' },
    ],
  },
  {
    id: 'loans',
    label: 'Loans',
    icon: Receipt,
    tabs: [
      { path: '/loans', label: 'Loans' },
    ],
  },
  {
    id: 'credit-cards',
    label: 'Credit Cards',
    icon: CreditCard,
    tabs: [
      { path: '/credit-cards', label: 'Overview' },
    ],
  },
  {
    id: 'forecast',
    label: 'Forecast',
    icon: LineChart,
    tabs: [
      { path: '/forecast', label: 'Projections' },
    ],
  },
  {
    id: 'taxes',
    label: 'Taxes',
    icon: Calculator,
    tabs: [
      { path: '/taxes', label: 'Calculator' },
    ],
  },
  {
    id: 'data',
    label: 'Data',
    icon: Database,
    tabs: [
      { path: '/subscriptions', label: 'Subscriptions' },
      { path: '/import', label: 'Import' },
    ],
  },
  {
    id: 'profile',
    label: 'Profile',
    icon: User,
    tabs: [
      { path: '/profile', label: 'Settings' },
      { path: '/categories', label: 'Categories' },
    ],
  },
];

function findSectionByPath(path: string): NavSection | undefined {
  return navSections.find(section =>
    section.tabs.some(tab => tab.path === path || (tab.path !== '/' && path.startsWith(tab.path)))
  );
}

function TopTabs({ section }: { section: NavSection }) {
  if (section.tabs.length <= 1) return null;

  return (
    <div className="bg-gray-800 border-b border-gray-700 px-4">
      <div className="flex gap-1">
        {section.tabs.map((tab) => (
          <NavLink
            key={tab.path}
            to={tab.path}
            end={tab.path === '/'}
            className={({ isActive }) =>
              `px-4 py-3 text-sm font-medium transition-colors border-b-2 -mb-px ${
                isActive
                  ? 'border-primary text-primary'
                  : 'border-transparent text-gray-400 hover:text-white hover:border-gray-500'
              }`
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </div>
    </div>
  );
}

function MainContent() {
  const location = useLocation();
  const currentSection = findSectionByPath(location.pathname);

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {currentSection && <TopTabs section={currentSection} />}
      <div className="flex-1 overflow-auto">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/transactions" element={<Transactions />} />
          <Route path="/account-activity" element={<AccountActivity />} />
          <Route path="/spending" element={<Spending />} />
          <Route path="/savings" element={<Savings />} />
          <Route path="/assets" element={<Assets />} />
          <Route path="/investments" element={<Investments />} />
          <Route path="/loans" element={<Loans />} />
          <Route path="/subscriptions" element={<Subscriptions />} />
          <Route path="/budgets" element={<Budgets />} />
          <Route path="/credit-cards" element={<CreditCards />} />
          <Route path="/forecast" element={<Forecast />} />
          <Route path="/taxes" element={<Taxes />} />
          <Route path="/import" element={<Import />} />
          <Route path="/categories" element={<Categories />} />
          <Route path="/profile" element={<Profile />} />
        </Routes>
      </div>
    </div>
  );
}

function Sidebar() {
  const location = useLocation();
  const navigate = useNavigate();
  const currentSection = findSectionByPath(location.pathname);

  const handleSectionClick = (section: NavSection) => {
    navigate(section.tabs[0].path);
  };

  return (
    <nav className="w-48 bg-gray-800 border-r border-gray-700 flex flex-col">
      <div className="p-4 border-b border-gray-700">
        <h1 className="text-lg font-bold text-primary flex items-center gap-2">
          <Wallet size={24} />
          Finance
        </h1>
      </div>
      <ul className="flex-1 py-2">
        {navSections.map((section) => {
          const Icon = section.icon;
          const isActive = currentSection?.id === section.id;

          return (
            <li key={section.id}>
              <button
                onClick={() => handleSectionClick(section)}
                className={`w-full flex items-center gap-3 px-4 py-3 hover:bg-gray-700 transition-colors text-left ${
                  isActive ? 'bg-gray-700 border-l-4 border-primary' : ''
                }`}
              >
                <Icon size={20} />
                <span className="text-sm">{section.label}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function App() {
  const [showLoading, setShowLoading] = useState(true);

  if (showLoading) {
    return <LoadingScreen onLaunch={() => setShowLoading(false)} />;
  }

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-gray-900 text-white flex">
        <Sidebar />
        <MainContent />
      </div>
    </BrowserRouter>
  );
}

export default App;
