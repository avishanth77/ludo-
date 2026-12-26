import React, { useEffect, useMemo, useState } from 'react';
import { Dices, RotateCcw, Shield, Trophy, Users, Volume2, VolumeX, Wifi } from 'lucide-react';
import {
  applyMoveLocal,
  applyRollLocal,
  createInitialGame,
  FINISH_POSITION,
  GameSnapshot,
  HOME_BASE_POSITION,
  HOME_PATH_START,
  PlayerColor,
  PlayerObj,
  toGlobalSquare,
} from './ludoEngine';
import { API_BASE, safeUUID, WS_BASE } from '../shared/api';

const HEX: Record<PlayerColor, string> = {
  red: '#DC2626',
  green: '#16A34A',
  yellow: '#CA8A04',
  blue: '#2563EB',
};

const BG_TINT: Record<PlayerColor, string> = {
  red: 'bg-red-500/15 border-red-500/50 text-red-200',
  green: 'bg-green-500/15 border-green-500/50 text-green-200',
  yellow: 'bg-yellow-500/15 border-yellow-500/50 text-yellow-200',
  blue: 'bg-blue-500/15 border-blue-500/50 text-blue-200',
};

// Classic 15x15 outer track coordinates (52 squares starting at Red's start square)
const TRACK_CELLS: [number, number][] = [
  [1, 6], [2, 6], [3, 6], [4, 6], [5, 6],
  [6, 5], [6, 4], [6, 3], [6, 2], [6, 1], [6, 0],
  [7, 0], [8, 0],
  [8, 1], [8, 2], [8, 3], [8, 4], [8, 5],
  [9, 6], [10, 6], [11, 6], [12, 6], [13, 6], [14, 6],
  [14, 7], [14, 8],
  [13, 8], [12, 8], [11, 8], [10, 8], [9, 8],
  [8, 9], [8, 10], [8, 11], [8, 12], [8, 13], [8, 14],
  [7, 14], [6, 14],
  [6, 13], [6, 12], [6, 11], [6, 10], [6, 9],
  [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8],
  [0, 7], [0, 6],
];

const HOME_PATHS: Record<PlayerColor, [number, number][]> = {
  red: [[1, 7], [2, 7], [3, 7], [4, 7], [5, 7]],
  green: [[7, 1], [7, 2], [7, 3], [7, 4], [7, 5]],
  yellow: [[13, 7], [12, 7], [11, 7], [10, 7], [9, 7]],
  blue: [[7, 13], [7, 12], [7, 11], [7, 10], [7, 9]],
};

const BASE_SPOTS: Record<PlayerColor, [number, number][]> = {
  red: [[1.8, 1.8], [3.8, 1.8], [1.8, 3.8], [3.8, 3.8]],
  green: [[10.8, 1.8], [12.8, 1.8], [10.8, 3.8], [12.8, 3.8]],
  yellow: [[10.8, 10.8], [12.8, 10.8], [10.8, 12.8], [12.8, 12.8]],
  blue: [[1.8, 10.8], [3.8, 10.8], [1.8, 12.8], [3.8, 12.8]],
};

const SAFE_STARS = new Set([0, 8, 13, 21, 26, 34, 39, 47]);
const CELL = 24;
const BOARD_PX = CELL * 15;

function getTokenCell(color: PlayerColor, tokenIdx: number, pos: number): [number, number] {
  if (pos === HOME_BASE_POSITION) return BASE_SPOTS[color][tokenIdx];
  if (pos === FINISH_POSITION) {
    const centerOffsets: Record<PlayerColor, [number, number]> = {
      red: [6.4, 7],
      green: [7, 6.4],
      yellow: [7.6, 7],
      blue: [7, 7.6],
    };
    return centerOffsets[color];
  }
  if (pos >= HOME_PATH_START) {
    const idx = Math.min(pos - HOME_PATH_START, 4);
    return HOME_PATHS[color][idx];
  }
  const g = toGlobalSquare(color, pos);
  if (g !== null) return TRACK_CELLS[g];
  return BASE_SPOTS[color][tokenIdx];
}

function playTone(freq: number, enabled: boolean) {
  if (!enabled || typeof window === 'undefined') return;
  try {
    const ctx = new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.value = freq;
    gain.gain.value = 0.08;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.09);
  } catch {
    // ignore audio restrictions
  }
}

export const PlayLudoPage: React.FC = () => {
  const [mode, setMode] = useState<'menu' | 'local' | 'online'>('menu');
  const [playerCount, setPlayerCount] = useState<number>(4);
  const [vsComputer, setVsComputer] = useState<boolean>(true);
  const [soundOn, setSoundOn] = useState<boolean>(true);

  const [game, setGame] = useState<GameSnapshot>(() => createInitialGame(4, true));
  const [validMoves, setValidMoves] = useState<number[]>([]);
  const [status, setStatus] = useState('Tap Roll Dice to start!');
  const [rolling, setRolling] = useState(false);

  // Online room state (optional — works with your Remote Dice Control Center!)
  const [onlineCode, setOnlineCode] = useState('');
  const [onlinePlayerName, setOnlinePlayerName] = useState('');
  const [onlineRoomControlled, setOnlineRoomControlled] = useState(false);
  const [onlineSessionId, setOnlineSessionId] = useState('');
  const [onlineError, setOnlineError] = useState('');
  const [onlineMyUserId, setOnlineMyUserId] = useState('');
  const [isPassAndPlayHost, setIsPassAndPlayHost] = useState(false);
  const [ws, setWs] = useState<WebSocket | null>(null);
  const [onlineState, setOnlineState] = useState<{
    current_turn_player_id?: string | null;
    players: { id: string; user_id?: string | null; display_name: string; color: PlayerColor; tokens: { token_index: number; position: number; state: string; is_safe: boolean }[] }[];
    last_dice_value?: number | null;
    turn_phase?: string;
    is_controlled?: boolean;
  } | null>(null);

  const startLocal = (count: number, ai: boolean) => {
    setPlayerCount(count);
    setVsComputer(ai);
    setGame(createInitialGame(count, ai));
    setValidMoves([]);
    setStatus('Red (You) — Roll the dice!');
    setMode('local');
  };

  const handleLocalRoll = () => {
    if (rolling || game.turnPhase !== 'awaiting_roll') return;
    setRolling(true);
    playTone(520, soundOn);
    setTimeout(() => {
      const dice = Math.floor(Math.random() * 6) + 1;
      const res = applyRollLocal(game, dice);
      setGame(res.next);
      setValidMoves(res.validMoves);
      setStatus(res.message);
      setRolling(false);
    }, 320);
  };

  const handleLocalMove = (tokenIndex: number) => {
    if (game.turnPhase !== 'awaiting_move' || !validMoves.includes(tokenIndex)) return;
    const res = applyMoveLocal(game, tokenIndex);
    setGame(res.next);
    setValidMoves([]);
    setStatus(res.message);
    playTone(res.captured ? 780 : 420, soundOn);
  };

  // Auto-play AI turns smoothly in vsComputer mode
  useEffect(() => {
    if (mode !== 'local') return;
    const cur = game.players[game.currentPlayerIndex];
    if (!cur?.isBot || game.turnPhase === 'finished') return;

    if (game.turnPhase === 'awaiting_roll' && !rolling) {
      const t = setTimeout(() => {
        const dice = Math.floor(Math.random() * 6) + 1;
        const res = applyRollLocal(game, dice);
        setGame(res.next);
        setValidMoves(res.validMoves);
        setStatus(res.message);
      }, 650);
      return () => clearTimeout(t);
    }
    if (game.turnPhase === 'awaiting_move' && validMoves.length > 0) {
      const t = setTimeout(() => {
        // Prefer unlocking or furthest token
        const pick = validMoves[0];
        const res = applyMoveLocal(game, pick);
        setGame(res.next);
        setValidMoves([]);
        setStatus(res.message);
      }, 650);
      return () => clearTimeout(t);
    }
  }, [mode, game, rolling, validMoves]);

  // Connect to a backend-hosted WebSocket room (used by both Online & Admin-Controlled Pass & Play)
  const connectRoomSocket = (roomCode: string, accessToken: string) => {
    const socket = new WebSocket(`${WS_BASE}/ws/rooms/${roomCode}`);
    socket.onopen = () => {
      socket.send(JSON.stringify({ event: 'auth', token: accessToken }));
    };
    socket.onmessage = (evt) => {
      const msg = JSON.parse(evt.data);
      if (msg.event === 'connection.ready') {
        setOnlineState(msg.payload);
        setOnlineSessionId(msg.payload.session_id || '');
        setOnlineRoomControlled(Boolean(msg.payload.is_controlled));
        setOnlineError('');
        setStatus(msg.payload.is_controlled ? 'Connected to CONTROLLED room!' : 'Connected to Fair Play room!');
      } else if (msg.event === 'game.started' || msg.event === 'room.updated') {
        setOnlineError('');
        setStatus('Game started! Roll the dice!');
        socket.send(JSON.stringify({ event: 'state.sync_request', payload: { last_seen_seq: msg.seq } }));
      } else if (msg.event === 'dice.rolled') {
        setOnlineError('');
        setStatus(`Rolled ${msg.payload.value}!`);
        setValidMoves(msg.payload.valid_token_indices || []);
        socket.send(JSON.stringify({ event: 'state.sync_request', payload: { last_seen_seq: msg.seq } }));
      } else if (msg.event === 'token.moved') {
        setOnlineError('');
        setValidMoves([]);
        socket.send(JSON.stringify({ event: 'state.sync_request', payload: { last_seen_seq: msg.seq } }));
      } else if (msg.event === 'error') {
        setOnlineError(msg.payload.message);
        setStatus(msg.payload.message);
      }
    };
    setWs(socket);
  };

  // Start a Local Pass & Play match hosted on backend so ONLY Admin Panel controls dice
  const startPassAndPlayAdminControlled = async (count: number) => {
    setOnlineError('');
    try {
      const uname = `local_${Math.floor(Math.random() * 99999)}`;
      const authRes = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: uname,
          email: `${uname}@example.com`,
          password: `Pass${Math.random().toString(36).slice(2)}!`,
          display_name: 'Red (Local)',
        }),
      });
      if (!authRes.ok) throw new Error('Could not start local session');
      const auth = await authRes.json();
      const meRes = await fetch(`${API_BASE}/users/me`, {
        headers: { Authorization: `Bearer ${auth.access_token}` },
      });
      if (meRes.ok) {
        const me = await meRes.json();
        setOnlineMyUserId(me.id);
      }
      const roomRes = await fetch(`${API_BASE}/rooms/local-controlled`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${auth.access_token}` },
        body: JSON.stringify({ name: 'Local Pass & Play', mode: 'controlled', max_players: count }),
      });
      if (!roomRes.ok) throw new Error('Could not create local controlled room');
      const room = await roomRes.json();
      setOnlineCode(room.room_code);
      setIsPassAndPlayHost(true);
      setOnlineRoomControlled(true);
      setPlayerCount(count);
      setValidMoves([]);
      connectRoomSocket(room.room_code, auth.access_token);
      setMode('online');
    } catch (err: unknown) {
      setOnlineError(err instanceof Error ? err.message : 'Failed to start');
      // Fallback to pure offline local play if backend is unreachable
      startLocal(count, false);
    }
  };

  // Quick Online Join via Backend REST + WS
  const joinOnlineRoom = async (e: React.FormEvent) => {
    e.preventDefault();
    setOnlineError('');
    setIsPassAndPlayHost(false);
    try {
      const uname = (onlinePlayerName.trim() || `player_${Math.floor(Math.random() * 9999)}`).replace(/[^a-zA-Z0-9_]/g, '_');
      const authRes = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: uname,
          email: `${uname}@example.com`,
          password: `Pass${Math.random().toString(36).slice(2)}!`,
          display_name: onlinePlayerName.trim() || uname,
        }),
      });
      if (!authRes.ok) throw new Error('Could not register guest player');
      const auth = await authRes.json();
      try {
        const meRes = await fetch(`${API_BASE}/users/me`, {
          headers: { Authorization: `Bearer ${auth.access_token}` },
        });
        if (meRes.ok) {
          const me = await meRes.json();
          setOnlineMyUserId(me.id);
        }
      } catch {
        // ignore
      }

      const code = onlineCode.trim().toUpperCase();
      const joinRes = await fetch(`${API_BASE}/rooms/${code}/join`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${auth.access_token}` },
        body: JSON.stringify({}),
      });
      if (!joinRes.ok) {
        const err = await joinRes.json().catch(() => ({}));
        throw new Error(err.detail || 'Room not found or full');
      }
      const room = await joinRes.json();
      setOnlineRoomControlled(Boolean(room.is_controlled));
      connectRoomSocket(code, auth.access_token);
      setMode('online');
    } catch (err: unknown) {
      setOnlineError(err instanceof Error ? err.message : 'Connection failed');
    }
  };

  useEffect(() => () => { ws?.close(); }, [ws]);

  const rollOnline = () => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    setOnlineError('');
    playTone(520, soundOn);
    ws.send(JSON.stringify({ event: 'dice.roll', payload: { idempotency_key: safeUUID() } }));
  };

  const myOnlinePlayer = mode === 'online'
    ? onlineState?.players.find((p) => p.user_id && p.user_id === onlineMyUserId)
    : undefined;
  const turnOnlinePlayer = mode === 'online'
    ? onlineState?.players.find((p) => p.id === onlineState?.current_turn_player_id)
    : undefined;
  const isMyOnlineTurn =
    mode === 'online' &&
    (isPassAndPlayHost || Boolean(myOnlinePlayer && myOnlinePlayer.id === onlineState?.current_turn_player_id));

  const moveOnline = (tokenIndex: number) => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ event: 'token.move', payload: { token_index: tokenIndex } }));
  };

  const displayPlayers: { id: string; name: string; color: PlayerColor; tokens: { token_index: number; position: number }[] }[] = useMemo(() => {
    if (mode === 'online' && onlineState) {
      return onlineState.players.map((p) => ({
        id: p.id,
        name: p.display_name,
        color: p.color,
        tokens: p.tokens,
      }));
    }
    return game.players;
  }, [mode, onlineState, game.players]);

  const currentPlayer: PlayerObj | undefined = mode === 'local' ? game.players[game.currentPlayerIndex] : undefined;
  const activeDice = mode === 'online' ? onlineState?.last_dice_value : game.lastDiceValue;
  const isFinished = mode === 'local' && game.turnPhase === 'finished';

  if (mode === 'menu') {
    return (
      <div className="min-h-screen bg-slate-950 p-4 text-slate-100">
        <div className="mx-auto max-w-md space-y-5 pt-6">
          <div className="text-center">
            <div className="mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-600/20 text-indigo-400 ring-1 ring-indigo-500/40">
              <Dices className="h-9 w-9" />
            </div>
            <h1 className="text-3xl font-extrabold tracking-tight">LODU Arena</h1>
            <p className="mt-1 text-sm text-slate-400">Play directly in Chrome — phone or PC</p>
          </div>

          <div className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Instant Play (No Login)</h2>
            <div className="grid grid-cols-3 gap-2">
              {[2, 3, 4].map((n) => (
                <button
                  key={n}
                  onClick={() => setPlayerCount(n)}
                  className={`rounded-xl border py-2 text-sm font-semibold ${playerCount === n ? 'border-indigo-500 bg-indigo-600/25 text-white' : 'border-slate-700 bg-slate-950 text-slate-400'}`}
                >
                  {n} Players
                </button>
              ))}
            </div>
            <button
              onClick={() => startLocal(playerCount, true)}
              className="w-full rounded-xl bg-indigo-600 py-3.5 text-sm font-bold text-white shadow-lg hover:bg-indigo-500"
            >
              Play vs Computer
            </button>
            <button
              onClick={() => startPassAndPlayAdminControlled(playerCount)}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-800 py-3 text-sm font-semibold text-white hover:bg-slate-700"
            >
              <Users className="h-4 w-4" /> Local Pass & Play (Admin Controlled)
            </button>
          </div>

          <form onSubmit={joinOnlineRoom} className="space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <div className="flex items-center gap-2">
              <Wifi className="h-4 w-4 text-amber-400" />
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Join Online / Controlled Room</h2>
            </div>
            <input
              value={onlinePlayerName}
              onChange={(e) => setOnlinePlayerName(e.target.value)}
              placeholder="Your name (optional)"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
            <input
              value={onlineCode}
              onChange={(e) => setOnlineCode(e.target.value.toUpperCase())}
              maxLength={6}
              required
              placeholder="6-Char Room Code (from Admin)"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 font-mono text-sm uppercase focus:border-indigo-500 focus:outline-none"
            />
            {onlineError && <p className="text-xs text-rose-400">{onlineError}</p>}
            <button type="submit" className="w-full rounded-xl bg-amber-600 py-3 text-sm font-bold text-white hover:bg-amber-500">
              Join Room
            </button>
          </form>

          <div className="text-center text-xs text-slate-500">
            <a href="/" className="hover:text-indigo-400">Open Admin Panel →</a>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-between bg-slate-950 p-3 text-slate-100">
      {/* Header */}
      <div className="flex w-full max-w-[420px] items-center justify-between gap-2">
        <button
          onClick={() => { ws?.close(); setIsPassAndPlayHost(false); setMode('menu'); }}
          className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-300"
        >
          ← Menu
        </button>
        {mode === 'online' && onlineRoomControlled && (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/50 bg-amber-500/20 px-2.5 py-1 text-[10px] font-bold text-amber-300">
            <Shield className="h-3 w-3" /> CONTROLLED ROOM {onlineCode ? `• ${onlineCode}` : ''}
          </span>
        )}
        <div className="flex items-center gap-1">
          <button onClick={() => setSoundOn(!soundOn)} className="rounded-lg border border-slate-800 bg-slate-900 p-1.5 text-slate-300" aria-label="Toggle sound">
            {soundOn ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
          </button>
          {mode === 'local' && (
            <button onClick={() => startLocal(playerCount, vsComputer)} className="rounded-lg border border-slate-800 bg-slate-900 p-1.5 text-slate-300" aria-label="Restart">
              <RotateCcw className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Classic 15x15 Ludo Board */}
      <div className="my-2 w-full max-w-[420px]">
        <svg viewBox={`0 0 ${BOARD_PX} ${BOARD_PX}`} className="w-full rounded-2xl border-2 border-slate-700 bg-slate-100 shadow-2xl">
          {/* 4 Yards */}
          <rect x={0} y={0} width={CELL * 6} height={CELL * 6} fill={HEX.red} />
          <rect x={CELL * 0.8} y={CELL * 0.8} width={CELL * 4.4} height={CELL * 4.4} rx={10} fill="#FFFFFF" />

          <rect x={CELL * 9} y={0} width={CELL * 6} height={CELL * 6} fill={HEX.green} />
          <rect x={CELL * 9.8} y={CELL * 0.8} width={CELL * 4.4} height={CELL * 4.4} rx={10} fill="#FFFFFF" />

          <rect x={CELL * 9} y={CELL * 9} width={CELL * 6} height={CELL * 6} fill={HEX.yellow} />
          <rect x={CELL * 9.8} y={CELL * 9.8} width={CELL * 4.4} height={CELL * 4.4} rx={10} fill="#FFFFFF" />

          <rect x={0} y={CELL * 9} width={CELL * 6} height={CELL * 6} fill={HEX.blue} />
          <rect x={CELL * 0.8} y={CELL * 9.8} width={CELL * 4.4} height={CELL * 4.4} rx={10} fill="#FFFFFF" />

          {/* Outer Track Squares */}
          {TRACK_CELLS.map(([gx, gy], idx) => {
            const fill = idx === 0 ? HEX.red : idx === 13 ? HEX.green : idx === 26 ? HEX.yellow : idx === 39 ? HEX.blue : '#FFFFFF';
            return (
              <g key={idx}>
                <rect x={gx * CELL} y={gy * CELL} width={CELL} height={CELL} fill={fill} stroke="#CBD5E1" strokeWidth={0.8} />
                {SAFE_STARS.has(idx) && (
                  <text x={gx * CELL + CELL / 2} y={gy * CELL + CELL * 0.7} textAnchor="middle" fontSize={12} fill={fill === '#FFFFFF' ? '#64748B' : '#FFFFFF'}>
                    ★
                  </text>
                )}
              </g>
            );
          })}

          {/* Colored Home Columns */}
          {(Object.keys(HOME_PATHS) as PlayerColor[]).map((color) =>
            HOME_PATHS[color].map(([gx, gy], i) => (
              <rect key={`${color}-${i}`} x={gx * CELL} y={gy * CELL} width={CELL} height={CELL} fill={HEX[color]} opacity={0.85} stroke="#E2E8F0" strokeWidth={0.8} />
            )),
          )}

          {/* Center Finish Triangles */}
          <polygon points={`${6 * CELL},${6 * CELL} ${9 * CELL},${6 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.green} />
          <polygon points={`${9 * CELL},${6 * CELL} ${9 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.yellow} />
          <polygon points={`${6 * CELL},${9 * CELL} ${9 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.blue} />
          <polygon points={`${6 * CELL},${6 * CELL} ${6 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.red} />

          {/* Base circles */}
          {(Object.keys(BASE_SPOTS) as PlayerColor[]).map((c) =>
            BASE_SPOTS[c].map(([bx, by], i) => (
              <circle key={`bs-${c}-${i}`} cx={bx * CELL + CELL / 2} cy={by * CELL + CELL / 2} r={CELL * 0.55} fill={HEX[c]} opacity={0.18} />
            )),
          )}

          {/* Tokens */}
          {displayPlayers.map((p) => {
            const isActiveTurn = mode === 'online'
              ? onlineState?.current_turn_player_id === p.id
              : currentPlayer?.id === p.id;
            return p.tokens.map((t) => {
              const [gx, gy] = getTokenCell(p.color, t.token_index, t.position);
              const cx = gx * CELL + CELL / 2;
              const cy = gy * CELL + CELL / 2;
              const movable = isActiveTurn && validMoves.includes(t.token_index);
              return (
                <g
                  key={`${p.id}-${t.token_index}`}
                  onClick={() => {
                    if (!movable) return;
                    if (mode === 'local') handleLocalMove(t.token_index);
                    else moveOnline(t.token_index);
                  }}
                  style={{ cursor: movable ? 'pointer' : 'default' }}
                >
                  {movable && (
                    <circle cx={cx} cy={cy} r={CELL * 0.58} fill="none" stroke="#FFFFFF" strokeWidth={3}>
                      <animate attributeName="r" values={`${CELL * 0.48};${CELL * 0.64};${CELL * 0.48}`} dur="0.9s" repeatCount="indefinite" />
                    </circle>
                  )}
                  <circle cx={cx} cy={cy} r={CELL * 0.42} fill={HEX[p.color]} stroke="#0F172A" strokeWidth={2} />
                  <circle cx={cx - 2} cy={cy - 2} r={CELL * 0.14} fill="#FFFFFF" opacity={0.55} />
                </g>
              );
            });
          })}
        </svg>
      </div>

      {/* Bottom Controls */}
      <div className="w-full max-w-[420px] rounded-2xl border border-slate-800 bg-slate-900 p-4 shadow-xl">
        {isFinished ? (
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-amber-300">
              <Trophy className="h-6 w-6" />
              <span className="font-bold">Winner: {game.players.find((p) => p.id === game.rankings[0])?.name}</span>
            </div>
            <button onClick={() => startLocal(playerCount, vsComputer)} className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-bold">
              Play Again
            </button>
          </div>
        ) : (
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0 flex-1">
              {currentPlayer && (
                <span className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${BG_TINT[currentPlayer.color]}`}>
                  {currentPlayer.name}
                </span>
              )}
              {mode === 'online' && onlineSessionId && (
                <div className="flex flex-wrap items-center gap-1.5">
                  {!isPassAndPlayHost && myOnlinePlayer && (
                    <span className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${BG_TINT[myOnlinePlayer.color]}`}>
                      You: {myOnlinePlayer.color}
                    </span>
                  )}
                  <span className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                    isPassAndPlayHost && turnOnlinePlayer
                      ? `border ${BG_TINT[turnOnlinePlayer.color]}`
                      : isMyOnlineTurn
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-slate-800 text-slate-400'
                  }`}>
                    {isPassAndPlayHost
                      ? `Turn: ${turnOnlinePlayer?.color || 'waiting'}`
                      : isMyOnlineTurn
                        ? 'Your Turn!'
                        : `Turn: ${turnOnlinePlayer?.color || 'waiting'}`}
                  </span>
                </div>
              )}
              <p className={`mt-1 truncate text-sm ${onlineError ? 'text-rose-300' : 'text-slate-200'}`}>
                {onlineError || status}
              </p>
            </div>
            <button
              onClick={mode === 'local' ? handleLocalRoll : rollOnline}
              disabled={mode === 'local' ? (rolling || game.turnPhase !== 'awaiting_roll' || Boolean(currentPlayer?.isBot)) : (!ws || !isMyOnlineTurn || onlineState?.turn_phase !== 'awaiting_roll')}
              className={`flex min-w-[96px] flex-col items-center justify-center rounded-2xl bg-indigo-600 px-4 py-3 text-white shadow-lg transition hover:bg-indigo-500 active:scale-95 disabled:opacity-40 ${rolling ? 'animate-bounce' : ''}`}
            >
              <Dices className="h-6 w-6" />
              <span className="mt-0.5 text-xs font-extrabold tabular-nums">
                {rolling ? '...' : activeDice ? `Dice: ${activeDice}` : 'ROLL'}
              </span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
