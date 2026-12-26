import React from 'react';
import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom';
import {
  Activity,
  Dices,
  FileText,
  Gamepad2,
  History,
  LayoutDashboard,
  LogOut,
  Settings,
  Shield,
  Users,
} from 'lucide-react';
import { AuthProvider, useAuth } from './shared/AuthContext';
import {
  AuditLogsPage,
  DashboardPage,
  DiceLogsPage,
  HistoryPage,
  LiveBoardPage,
  LoginPage,
  PlayersPage,
  RoomsPage,
  SettingsPage,
} from './pages/AdminPages';
import { RemoteDiceControlPage } from './pages/RemoteDiceControlPage';
import { PlayLudoPage } from './play/PlayLudoPage';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/live-games', label: 'Live Games', icon: Activity },
  { to: '/rooms', label: 'Game Rooms', icon: Gamepad2 },
  { to: '/players', label: 'Players', icon: Users },
  { to: '/dice-control', label: 'Dice Control', icon: Dices },
  { to: '/live-board', label: 'Live Board', icon: Shield },
  { to: '/history', label: 'Game History', icon: History },
  { to: '/logs/dice', label: 'Dice Logs', icon: FileText },
  { to: '/logs/audit', label: 'Audit Logs', icon: Shield },
  { to: '/settings', label: 'Settings', icon: Settings },
];

const Shell: React.FC = () => {
  const { admin, loading, logout } = useAuth();
  if (loading) return <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-400">Loading...</div>;
  if (!admin) return <LoginPage />;

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <aside className="hidden w-60 flex-col border-r border-slate-800 bg-slate-900 p-4 md:flex">
        <div className="mb-6 flex items-center gap-2 px-2 text-lg font-bold">
          <Dices className="h-6 w-6 text-brand" />
          <span>LODU Admin</span>
        </div>
        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  isActive ? 'bg-brand text-white' : 'text-slate-300 hover:bg-slate-800'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <button
          onClick={logout}
          className="mt-4 flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800 hover:text-white"
        >
          <LogOut className="h-4 w-4" /> Sign Out ({admin.username})
        </button>
      </aside>
      <main className="flex-1 overflow-y-auto p-6">
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/live-games" element={<RoomsPage onlyLive />} />
          <Route path="/rooms" element={<RoomsPage />} />
          <Route path="/players" element={<PlayersPage />} />
          <Route path="/dice-control" element={<RemoteDiceControlPage />} />
          <Route path="/live-board" element={<LiveBoardPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/logs/dice" element={<DiceLogsPage />} />
          <Route path="/logs/audit" element={<AuditLogsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
};

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/play" element={<PlayLudoPage />} />
          <Route path="/*" element={<Shell />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
