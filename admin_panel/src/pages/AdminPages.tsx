import React, { useEffect, useState } from 'react';
import { Shield, Plus } from 'lucide-react';
import { apiRequest, DashboardStats, LiveRoomState, RoomItem } from '../shared/api';
import { useAuth } from '../shared/AuthContext';
import { LiveLudoBoard } from '../shared/LiveLudoBoard';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(email, password);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <form onSubmit={onSubmit} className="w-full max-w-md space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-2xl">
        <div className="flex items-center gap-2 text-brand">
          <Shield className="h-7 w-7" />
          <h1 className="text-xl font-bold text-white">LODU Admin Console</h1>
        </div>
        <p className="text-sm text-slate-400">Sign in with your authorized administrator account.</p>
        {error && <div className="rounded-lg bg-rose-950 p-3 text-sm text-rose-200">{error}</div>}
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-300">Email</label>
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-brand focus:outline-none" />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-300">Password</label>
          <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-brand focus:outline-none" />
        </div>
        <button type="submit" disabled={submitting}
          className="w-full rounded-lg bg-brand py-2.5 text-sm font-semibold text-white hover:bg-brand-hover disabled:opacity-50">
          {submitting ? 'Signing in...' : 'Sign In'}
        </button>
        <div className="pt-2 text-center">
          <a href="/play" className="text-xs font-medium text-indigo-400 hover:text-indigo-300">
            Play the Ludo Game →
          </a>
        </div>
      </form>
    </div>
  );
};

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<DashboardStats>('/admin/dashboard/stats').then(setStats).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-200">{error}</div>;
  if (!stats) return <div className="grid grid-cols-2 gap-4 md:grid-cols-4">{Array.from({ length: 7 }).map((_, i) => <div key={i} className="h-24 animate-pulse rounded-xl bg-slate-900" />)}</div>;

  const cards = [
    ['Total Players', stats.total_players],
    ['Online Players', stats.online_players],
    ['Active Games', stats.active_games],
    ['Completed Games', stats.completed_games],
    ['Controlled Rooms', stats.controlled_rooms],
    ['Total Dice Rolls', stats.total_dice_rolls],
    ['Remote Dice Commands', stats.remote_dice_commands],
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Dashboard Overview</h1>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map(([label, value]) => (
          <div key={String(label)} className="rounded-xl border border-slate-800 bg-slate-900 p-5">
            <div className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</div>
            <div className="mt-2 text-3xl font-bold text-white tabular-nums">{value}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const RoomsPage: React.FC<{ onlyLive?: boolean }> = ({ onlyLive }) => {
  const { hasPermission } = useAuth();
  const [rooms, setRooms] = useState<RoomItem[]>([]);
  const [newName, setNewName] = useState('');
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    const q = onlyLive ? '?status=in_progress' : '';
    apiRequest<{ items: RoomItem[] }>(`/admin/rooms${q}`).then((d) => setRooms(d.items)).catch((e) => setError(e.message));
  };

  useEffect(() => { load(); }, [onlyLive]);

  const createControlled = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    try {
      await apiRequest('/admin/rooms', {
        method: 'POST',
        body: JSON.stringify({ name: newName.trim(), max_players: 4, remote_control_enabled: true }),
      });
      setNewName('');
      load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to create room');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{onlyLive ? 'Live Games' : 'Game Rooms'}</h1>
        {!onlyLive && hasPermission('rooms:manage') && (
          <form onSubmit={createControlled} className="flex gap-2">
            <input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Controlled room name"
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm focus:border-brand focus:outline-none" />
            <button type="submit" className="inline-flex items-center gap-1 rounded-lg bg-brand px-3 py-2 text-sm font-semibold hover:bg-brand-hover">
              <Plus className="h-4 w-4" /> Create Controlled
            </button>
          </form>
        )}
      </div>
      {error && <div className="rounded-lg bg-rose-950 p-3 text-sm text-rose-200">{error}</div>}
      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr><th className="p-3">Code</th><th className="p-3">Name</th><th className="p-3">Mode</th><th className="p-3">Status</th><th className="p-3">Remote Control</th></tr>
          </thead>
          <tbody>
            {rooms.map((r) => (
              <tr key={r.id} className="border-b border-slate-800/60">
                <td className="p-3 font-mono font-bold text-indigo-300">{r.room_code}</td>
                <td className="p-3">{r.name}</td>
                <td className="p-3">
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${r.mode === 'controlled' ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/20 text-emerald-300'}`}>
                    {r.mode === 'controlled' ? 'CONTROLLED' : 'FAIR PLAY'}
                  </span>
                </td>
                <td className="p-3 text-slate-300">{r.status}</td>
                <td className="p-3">{r.remote_control_enabled ? 'ON' : 'OFF'}</td>
              </tr>
            ))}
            {rooms.length === 0 && <tr><td colSpan={5} className="p-6 text-center text-slate-500">No rooms found.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const PlayersPage: React.FC = () => {
  const [players, setPlayers] = useState<{ id: string; username: string; email: string; is_active: boolean; is_online: boolean; total_games: number; total_wins: number }[]>([]);
  const [search, setSearch] = useState('');

  const load = (q = '') => {
    apiRequest<{ items: typeof players }>(`/admin/players${q ? `?search=${encodeURIComponent(q)}` : ''}`).then((d) => setPlayers(d.items));
  };
  useEffect(() => { load(); }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Player Management</h1>
        <input value={search} onChange={(e) => { setSearch(e.target.value); load(e.target.value); }} placeholder="Search username or email..."
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm focus:border-brand focus:outline-none" />
      </div>
      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr><th className="p-3">Username</th><th className="p-3">Email</th><th className="p-3">Online</th><th className="p-3">Games / Wins</th><th className="p-3">Status</th></tr>
          </thead>
          <tbody>
            {players.map((p) => (
              <tr key={p.id} className="border-b border-slate-800/60">
                <td className="p-3 font-medium">{p.username}</td>
                <td className="p-3 text-slate-400">{p.email}</td>
                <td className="p-3">{p.is_online ? 'Online' : 'Offline'}</td>
                <td className="p-3 tabular-nums">{p.total_games} / {p.total_wins}</td>
                <td className="p-3">{p.is_active ? 'Active' : 'Suspended'}</td>
              </tr>
            ))}
            {players.length === 0 && <tr><td colSpan={5} className="p-6 text-center text-slate-500">No players found.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const LiveBoardPage: React.FC = () => {
  const [rooms, setRooms] = useState<RoomItem[]>([]);
  const [roomId, setRoomId] = useState('');
  const [live, setLive] = useState<LiveRoomState | null>(null);

  useEffect(() => {
    apiRequest<{ items: RoomItem[] }>('/admin/rooms').then((d) => {
      setRooms(d.items);
      if (d.items[0]) setRoomId(d.items[0].id);
    });
  }, []);

  useEffect(() => {
    if (roomId) apiRequest<LiveRoomState>(`/admin/rooms/${roomId}/live`).then(setLive);
  }, [roomId]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Live Game Board</h1>
        <select value={roomId} onChange={(e) => setRoomId(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm">
          {rooms.map((r) => <option key={r.id} value={r.id}>{r.room_code} — {r.name}</option>)}
        </select>
      </div>
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-8">
        <LiveLudoBoard players={live?.players || []} currentTurnPlayerId={live?.current_turn_player_id} />
      </div>
    </div>
  );
};

export const HistoryPage: React.FC = () => {
  const [items, setItems] = useState<{ session_id: string; room_code: string; room_name: string; mode: string; ended_at: string | null }[]>([]);
  useEffect(() => { apiRequest<{ items: typeof items }>('/admin/history').then((d) => setItems(d.items)); }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Game History</h1>
      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400"><tr><th className="p-3">Code</th><th className="p-3">Room</th><th className="p-3">Mode</th><th className="p-3">Ended</th></tr></thead>
          <tbody>
            {items.map((i) => <tr key={i.session_id} className="border-b border-slate-800/60"><td className="p-3 font-mono">{i.room_code}</td><td className="p-3">{i.room_name}</td><td className="p-3">{i.mode}</td><td className="p-3 text-slate-400">{i.ended_at || '—'}</td></tr>)}
            {items.length === 0 && <tr><td colSpan={4} className="p-6 text-center text-slate-500">No completed games yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const DiceLogsPage: React.FC = () => {
  const [items, setItems] = useState<{ id: string; value: number; source: string; turn_number: number; rolled_at: string }[]>([]);
  useEffect(() => { apiRequest<{ items: typeof items }>('/admin/logs/dice').then((d) => setItems(d.items)); }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Dice Activity Logs</h1>
      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400"><tr><th className="p-3">Turn</th><th className="p-3">Value</th><th className="p-3">Source</th><th className="p-3">Timestamp</th></tr></thead>
          <tbody>
            {items.map((i) => (
              <tr key={i.id} className="border-b border-slate-800/60">
                <td className="p-3 tabular-nums">#{i.turn_number}</td>
                <td className="p-3 font-bold tabular-nums">{i.value}</td>
                <td className="p-3">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${i.source === 'remote_control' ? 'bg-amber-500/20 text-amber-300' : 'bg-emerald-500/20 text-emerald-300'}`}>
                    {i.source}
                  </span>
                </td>
                <td className="p-3 text-slate-400">{i.rolled_at}</td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan={4} className="p-6 text-center text-slate-500">No dice rolls recorded yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const AuditLogsPage: React.FC = () => {
  const [items, setItems] = useState<{ id: string; actor_type: string; action: string; entity_type: string; ip_address: string | null; created_at: string }[]>([]);
  useEffect(() => { apiRequest<{ items: typeof items }>('/admin/logs/audit').then((d) => setItems(d.items)); }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Admin Activity Logs</h1>
      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400"><tr><th className="p-3">Action</th><th className="p-3">Actor</th><th className="p-3">Entity</th><th className="p-3">IP</th><th className="p-3">Time</th></tr></thead>
          <tbody>
            {items.map((i) => <tr key={i.id} className="border-b border-slate-800/60"><td className="p-3 font-mono text-xs text-indigo-300">{i.action}</td><td className="p-3">{i.actor_type}</td><td className="p-3">{i.entity_type}</td><td className="p-3 text-slate-400">{i.ip_address || '—'}</td><td className="p-3 text-slate-400">{i.created_at}</td></tr>)}
            {items.length === 0 && <tr><td colSpan={5} className="p-6 text-center text-slate-500">No audit entries yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const [cfg, setCfg] = useState<Record<string, boolean | number> | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => { apiRequest<Record<string, boolean | number>>('/admin/settings').then(setCfg); }, []);

  const save = async () => {
    if (!cfg) return;
    await apiRequest('/admin/settings', { method: 'PATCH', body: JSON.stringify(cfg) });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  if (!cfg) return <div className="text-slate-400">Loading settings...</div>;

  return (
    <div className="max-w-xl space-y-4">
      <h1 className="text-2xl font-bold">Global Game Settings</h1>
      <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-900 p-5">
        {['extra_turn_on_six', 'extra_turn_on_capture', 'extra_turn_on_home', 'three_sixes_penalty', 'allow_safe_zone_stacking'].map((key) => (
          <label key={key} className="flex items-center justify-between text-sm">
            <span className="capitalize text-slate-200">{key.replaceAll('_', ' ')}</span>
            <input type="checkbox" checked={Boolean(cfg[key])} onChange={(e) => setCfg({ ...cfg, [key]: e.target.checked })} />
          </label>
        ))}
        <button onClick={save} className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white hover:bg-brand-hover">
          {saved ? 'Saved!' : 'Save Rules'}
        </button>
      </div>
    </div>
  );
};
