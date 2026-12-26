import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Dice1,
  Dice2,
  Dice3,
  Dice4,
  Dice5,
  Dice6,
  Pause,
  Play,
  RotateCcw,
  ShieldAlert,
  Trash2,
  Wifi,
  WifiOff,
  XCircle,
} from 'lucide-react';
import {
  apiRequest,
  getAccessToken,
  LiveRoomState,
  RoomItem,
  safeUUID,
  WS_BASE,
} from '../shared/api';
import { useAuth } from '../shared/AuthContext';
import { LiveLudoBoard } from '../shared/LiveLudoBoard';

const DICE_ICONS = [Dice1, Dice2, Dice3, Dice4, Dice5, Dice6];
const COLOR_BADGE: Record<string, string> = {
  red: 'border-red-500/60 bg-red-500/10 text-red-300',
  green: 'border-green-500/60 bg-green-500/10 text-green-300',
  yellow: 'border-yellow-500/60 bg-yellow-500/10 text-yellow-300',
  blue: 'border-blue-500/60 bg-blue-500/10 text-blue-300',
};

export const RemoteDiceControlPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission('dice_control:write');
  const canManage = hasPermission('rooms:manage');

  const [rooms, setRooms] = useState<RoomItem[]>([]);
  const [selectedRoomId, setSelectedRoomId] = useState<string>('');
  const [live, setLive] = useState<LiveRoomState | null>(null);
  const [selectedPlayerId, setSelectedPlayerId] = useState<string>('');
  const [selectedDice, setSelectedDice] = useState<number>(6);
  const [sequence, setSequence] = useState<number[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [activityLog, setActivityLog] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  const pushLog = useCallback((msg: string) => {
    const ts = new Date().toLocaleTimeString();
    setActivityLog((prev) => [`[${ts}] ${msg}`, ...prev].slice(0, 40));
  }, []);

  const loadRooms = useCallback(async () => {
    try {
      const data = await apiRequest<{ items: RoomItem[] }>('/admin/rooms');
      setRooms(data.items);
      if (!selectedRoomId && data.items.length > 0) {
        const preferred = data.items.find((r) => r.mode === 'controlled') || data.items[0];
        setSelectedRoomId(preferred.id);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load rooms');
    }
  }, [selectedRoomId]);

  const loadLive = useCallback(async (roomId: string) => {
    if (!roomId) return;
    try {
      const state = await apiRequest<LiveRoomState>(`/admin/rooms/${roomId}/live`);
      setLive(state);
      if (state.current_turn_player_id) {
        setSelectedPlayerId(state.current_turn_player_id);
      } else if (state.players.length > 0) {
        setSelectedPlayerId((prev) =>
          state.players.some((p) => p.id === prev) ? prev : state.players[0].id,
        );
      }
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load room state');
    }
  }, []);

  useEffect(() => {
    loadRooms();
  }, [loadRooms]);

  useEffect(() => {
    if (!selectedRoomId) return;
    loadLive(selectedRoomId);

    const token = getAccessToken();
    if (!token) return;
    const ws = new WebSocket(`${WS_BASE}/ws/admin/rooms/${selectedRoomId}`);
    wsRef.current = ws;

    ws.onopen = () => {
      ws.send(JSON.stringify({ event: 'auth', token }));
    };
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.event === 'connection.ready') {
          setWsConnected(true);
          pushLog('Connected to live room channel');
        } else if (msg.event === 'dice.rolled') {
          pushLog(`Dice rolled: ${msg.payload.value} (${msg.payload.source_admin_only || 'random'})`);
          loadLive(selectedRoomId);
        } else if (msg.event === 'token.moved') {
          pushLog(`Token #${msg.payload.token_index} moved ${msg.payload.from_position} → ${msg.payload.to_position}`);
          loadLive(selectedRoomId);
        } else if (msg.event === 'dice.command.updated') {
          pushLog(`Command updated: forced ${msg.payload.forced_value} (${msg.payload.status})`);
          loadLive(selectedRoomId);
        } else if (msg.event === 'room.updated') {
          pushLog(`Remote control toggled: ${msg.payload.remote_control_enabled ? 'ON' : 'OFF'}`);
          loadLive(selectedRoomId);
        } else if (msg.event === 'error') {
          setError(msg.payload.message);
        }
      } catch {
        // ignore malformed frame
      }
    };
    ws.onclose = () => setWsConnected(false);
    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [selectedRoomId, loadLive, pushLog]);

  const toggleControl = async () => {
    if (!live || !canWrite) return;
    setBusy(true);
    try {
      await apiRequest(`/admin/rooms/${live.room_id}/control`, {
        method: 'POST',
        body: JSON.stringify({ enabled: !live.remote_control_enabled }),
      });
      await loadLive(live.room_id);
      pushLog(`Remote control turned ${!live.remote_control_enabled ? 'ON' : 'OFF'}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Toggle failed');
    } finally {
      setBusy(false);
    }
  };

  const sendCommand = async () => {
    if (!live || !selectedPlayerId || !canWrite) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest(`/admin/rooms/${live.room_id}/dice-commands`, {
        method: 'POST',
        headers: { 'Idempotency-Key': `admin-${safeUUID()}` },
        body: JSON.stringify({
          target_player_id: selectedPlayerId,
          value: selectedDice,
          reason: 'Admin panel single command',
        }),
      });
      const targetColor = live.players.find((p) => p.id === selectedPlayerId)?.color?.toUpperCase() || '';
      pushLog(`Queued dice value ${selectedDice}${targetColor ? ` for ${targetColor}` : ''}`);
      await loadLive(live.room_id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to send command');
    } finally {
      setBusy(false);
    }
  };

  const sendSequence = async () => {
    if (!live || !selectedPlayerId || sequence.length === 0 || !canWrite) return;
    setBusy(true);
    setError(null);
    try {
      await apiRequest(`/admin/rooms/${live.room_id}/dice-commands/sequence`, {
        method: 'POST',
        headers: { 'Idempotency-Key': `seq-${safeUUID()}` },
        body: JSON.stringify({
          target_player_id: selectedPlayerId,
          values: sequence,
          reason: 'Admin panel sequence',
        }),
      });
      pushLog(`Queued sequence [${sequence.join(', ')}]`);
      setSequence([]);
      await loadLive(live.room_id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to send sequence');
    } finally {
      setBusy(false);
    }
  };

  const cancelCommand = async (id: string) => {
    if (!live || !canWrite) return;
    try {
      await apiRequest(`/admin/dice-commands/${id}`, { method: 'DELETE' });
      pushLog(`Cancelled command ${id.slice(0, 8)}`);
      await loadLive(live.room_id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Cancel failed');
    }
  };

  const roomAction = async (action: 'start' | 'pause' | 'resume' | 'restart') => {
    if (!live || !canManage) return;
    if (action === 'restart' && !window.confirm('Restart this game session? Current progress will be aborted.')) return;
    try {
      await apiRequest(`/admin/rooms/${live.room_id}/${action}`, { method: 'POST' });
      pushLog(`Game action: ${action}`);
      await loadLive(live.room_id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : `Failed to ${action}`);
    }
  };

  const isFairPlay = live && !live.is_controlled;

  return (
    <div className="space-y-4">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedRoomId}
            onChange={(e) => setSelectedRoomId(e.target.value)}
            aria-label="Select game room"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm focus:border-brand focus:outline-none"
          >
            {rooms.length === 0 && <option value="">No rooms available</option>}
            {rooms.map((r) => (
              <option key={r.id} value={r.id}>
                {r.room_code} — {r.name} ({r.mode === 'controlled' ? 'CONTROLLED' : 'FAIR PLAY'})
              </option>
            ))}
          </select>

          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
              wsConnected ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/15 text-rose-300'
            }`}
          >
            {wsConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            {wsConnected ? 'Live Connected' : 'Disconnected'}
          </span>

          {live && (
            <button
              onClick={toggleControl}
              disabled={!canWrite || busy || Boolean(isFairPlay)}
              title={isFairPlay ? 'Locked in Fair Play Mode' : 'Toggle remote dice control'}
              className={`rounded-lg px-3 py-2 text-xs font-semibold transition ${
                isFairPlay
                  ? 'cursor-not-allowed bg-slate-800 text-slate-500'
                  : live.remote_control_enabled
                    ? 'bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/50 hover:bg-amber-500/30'
                    : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {isFairPlay ? 'Fair Play Locked' : `Remote Control: ${live.remote_control_enabled ? 'ON' : 'OFF'}`}
            </button>
          )}
        </div>

        <div className="flex items-center gap-2">
          {live?.room_status === 'waiting' && (
            <button
              onClick={() => roomAction('start')}
              disabled={!canManage || !live}
              className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
            >
              <Play className="h-3.5 w-3.5" /> Start Game
            </button>
          )}
          <button
            onClick={() => roomAction('pause')}
            disabled={!canManage || !live}
            className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-3 py-2 text-xs font-medium hover:bg-slate-700 disabled:opacity-40"
          >
            <Pause className="h-3.5 w-3.5" /> Pause
          </button>
          <button
            onClick={() => roomAction('resume')}
            disabled={!canManage || !live}
            className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-3 py-2 text-xs font-medium hover:bg-slate-700 disabled:opacity-40"
          >
            <Play className="h-3.5 w-3.5" /> Resume
          </button>
          <button
            onClick={() => roomAction('restart')}
            disabled={!canManage || !live}
            className="inline-flex items-center gap-1 rounded-lg bg-rose-950 px-3 py-2 text-xs font-medium text-rose-300 hover:bg-rose-900 disabled:opacity-40"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Restart
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-950/60 px-4 py-2.5 text-sm text-rose-200">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Main 3-Column Control Center */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        {/* Left: Player Selection & Dice Controls */}
        <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-4 xl:col-span-4">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
            1. Select Player
          </h2>
          <div className="grid grid-cols-2 gap-2">
            {(live?.players || []).map((p) => {
              const isTurn = live?.current_turn_player_id === p.id;
              const isSelected = selectedPlayerId === p.id;
              return (
                <button
                  key={p.id}
                  onClick={() => setSelectedPlayerId(p.id)}
                  className={`rounded-xl border p-3 text-left transition ${COLOR_BADGE[p.color]} ${
                    isSelected ? 'ring-2 ring-white' : 'opacity-80 hover:opacity-100'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase">{p.color}</span>
                    {isTurn && (
                      <span className="rounded bg-white/20 px-1.5 py-0.5 text-[10px] font-semibold">
                        TURN
                      </span>
                    )}
                  </div>
                  <div className="mt-1 truncate text-sm font-medium text-white">{p.display_name}</div>
                </button>
              );
            })}
            {(live?.players || []).length === 0 && (
              <p className="col-span-2 text-xs text-slate-400">No players seated yet.</p>
            )}
          </div>

          <h2 className="pt-2 text-sm font-semibold uppercase tracking-wider text-slate-400">
            2. Next Dice Result (1–6)
          </h2>
          <div className="grid grid-cols-3 gap-2">
            {[1, 2, 3, 4, 5, 6].map((val) => {
              const Icon = DICE_ICONS[val - 1];
              const active = selectedDice === val;
              return (
                <button
                  key={val}
                  onClick={() => setSelectedDice(val)}
                  className={`flex min-h-[52px] flex-col items-center justify-center rounded-xl border text-sm font-bold tabular-nums transition ${
                    active
                      ? 'border-brand bg-brand/25 text-white ring-2 ring-brand'
                      : 'border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-500'
                  }`}
                >
                  <Icon className="h-5 w-5" />
                  <span>{val}</span>
                </button>
              );
            })}
          </div>

          <button
            onClick={sendCommand}
            disabled={!canWrite || busy || !live?.remote_control_enabled || !selectedPlayerId}
            className="w-full rounded-xl bg-brand px-4 py-3 text-sm font-semibold text-white transition hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-40"
          >
            Send Dice Command ({selectedDice})
          </button>

          {/* Sequence Builder */}
          <div className="border-t border-slate-800 pt-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Sequence Queue
              </h3>
              <button
                onClick={() => setSequence([])}
                className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white"
              >
                <Trash2 className="h-3 w-3" /> Clear
              </button>
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {[1, 2, 3, 4, 5, 6].map((val) => (
                <button
                  key={`seq-${val}`}
                  onClick={() => setSequence((s) => (s.length < 20 ? [...s, val] : s))}
                  className="h-8 w-8 rounded-lg border border-slate-700 bg-slate-950 text-xs font-bold hover:border-brand"
                >
                  +{val}
                </button>
              ))}
            </div>
            {sequence.length > 0 && (
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                {sequence.map((val, i) => (
                  <span key={`${i}-${val}`} className="rounded bg-indigo-500/20 px-2 py-1 text-xs font-bold text-indigo-200 tabular-nums">
                    {val}
                  </span>
                ))}
                <button
                  onClick={sendSequence}
                  disabled={!canWrite || busy || !live?.remote_control_enabled}
                  className="ml-auto rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold hover:bg-indigo-500 disabled:opacity-40"
                >
                  Queue {sequence.length} Rolls
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Center: Live Game Board Preview */}
        <div className="flex flex-col items-center justify-center rounded-xl border border-slate-800 bg-slate-900 p-4 xl:col-span-4">
          <div className="mb-3 flex w-full items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
              Live Game Board
            </h2>
            <span className="text-xs text-slate-400 tabular-nums">
              Turn #{live?.current_turn_number ?? 0} • Last Dice: {live?.last_dice_value ?? '—'}
            </span>
          </div>
          <LiveLudoBoard
            players={live?.players || []}
            currentTurnPlayerId={live?.current_turn_player_id}
          />
        </div>

        {/* Right: Pending Commands & Real-Time Activity Log */}
        <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-4 xl:col-span-4">
          <div>
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
              Pending Commands ({live?.pending_commands?.length ?? 0})
            </h2>
            <div className="mt-2 space-y-2 max-h-48 overflow-y-auto">
              {(live?.pending_commands || []).map((cmd) => {
                const targetPlayer = live?.players.find((p) => p.id === cmd.target_player_id);
                const colorClass = targetPlayer
                  ? COLOR_BADGE[targetPlayer.color]
                  : 'border-slate-600 bg-slate-800 text-slate-300';
                return (
                  <div
                    key={cmd.id}
                    className="flex items-center justify-between rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${colorClass}`}>
                        {targetPlayer?.color || 'Unknown'}
                      </span>
                      <span className="font-bold text-amber-300 tabular-nums">Force {cmd.forced_value}</span>
                      <span className="text-slate-400">#{cmd.sequence_order + 1}</span>
                    </div>
                    <button
                      onClick={() => cancelCommand(cmd.id)}
                      disabled={!canWrite}
                      className="inline-flex items-center gap-1 text-rose-300 hover:text-rose-200 disabled:opacity-40"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  </div>
                );
              })}
              {(live?.pending_commands || []).length === 0 && (
                <p className="text-xs text-slate-500">No pending commands. Next roll falls back to CSPRNG.</p>
              )}
            </div>
          </div>

          <div className="border-t border-slate-800 pt-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
              Real-Time Activity Log
            </h2>
            <div className="mt-2 max-h-60 space-y-1 overflow-y-auto rounded-lg bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
              {activityLog.map((line, i) => (
                <div key={i}>{line}</div>
              ))}
              {activityLog.length === 0 && <div className="text-slate-500">Waiting for live events...</div>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
