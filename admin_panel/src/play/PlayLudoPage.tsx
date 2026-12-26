import React, { useEffect, useMemo, useState } from 'react';
import {
  LogOut,
  MessageSquare,
  RotateCcw,
  Send,
  Shield,
  Trophy,
  Users,
  Volume2,
  VolumeX,
  Wifi,
  X,
} from 'lucide-react';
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
import { DiceFace } from './DiceFace';
import {
  playCapture,
  playCoinHop,
  playCoinUnlock,
  playDiceRoll,
  playHome,
  playWin,
} from './sounds';

const HEX: Record<PlayerColor, string> = {
  red: '#E11D2E',
  green: '#15803D',
  yellow: '#FACC15',
  blue: '#0EA5E9',
};

const HEX_DARK: Record<PlayerColor, string> = {
  red: '#991B1B',
  green: '#14532D',
  yellow: '#A16207',
  blue: '#0369A1',
};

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
  red: [[1.3, 1.3], [3.7, 1.3], [1.3, 3.7], [3.7, 3.7]],
  green: [[10.3, 1.3], [12.7, 1.3], [10.3, 3.7], [12.7, 3.7]],
  yellow: [[10.3, 10.3], [12.7, 10.3], [10.3, 12.7], [12.7, 12.7]],
  blue: [[1.3, 10.3], [3.7, 10.3], [1.3, 12.7], [3.7, 12.7]],
};

const SAFE_STARS = new Set([0, 8, 13, 21, 26, 34, 39, 47]);
const CELL = 32;
const BOARD_PX = CELL * 15;

const ROYAL_BG: React.CSSProperties = {
  background:
    'radial-gradient(circle at 20% 25%, rgba(245, 158, 11, 0.25), transparent 42%), radial-gradient(circle at 80% 75%, rgba(225, 29, 72, 0.3), transparent 48%), linear-gradient(135deg, #2d0a31 0%, #4c1130 45%, #1e0b2e 100%)',
};

function getTokenCell(color: PlayerColor, tokenIdx: number, pos: number): [number, number] {
  if (pos === HOME_BASE_POSITION) return BASE_SPOTS[color][tokenIdx];
  if (pos === FINISH_POSITION) {
    const centerOffsets: Record<PlayerColor, [number, number]> = {
      red: [6.3, 7],
      green: [7, 6.3],
      yellow: [7.7, 7],
      blue: [7, 7.7],
    };
    return centerOffsets[color];
  }
  if (pos >= HOME_PATH_START) {
    return HOME_PATHS[color][Math.min(pos - HOME_PATH_START, 4)];
  }
  const g = toGlobalSquare(color, pos);
  if (g !== null) return TRACK_CELLS[g];
  return BASE_SPOTS[color][tokenIdx];
}

function stackOffset(index: number, total: number): [number, number, number] {
  if (total <= 1) return [0, 0, 1];
  if (total === 2) {
    return index === 0 ? [-7, 0, 0.72] : [7, 0, 0.72];
  }
  if (total === 3) {
    const pts: [number, number][] = [[0, -6.5], [-7, 5.5], [7, 5.5]];
    return [pts[index][0], pts[index][1], 0.66];
  }
  const col = index % 2;
  const row = Math.floor(index / 2);
  const spread = total <= 4 ? 6.5 : 5.5;
  return [(col === 0 ? -spread : spread), (row === 0 ? -spread : spread), total <= 4 ? 0.62 : 0.54];
}

/** Crisp classic Ludo pawn-shaped token SVG */
const PawnToken: React.FC<{
  cx: number;
  cy: number;
  color: PlayerColor;
  movable: boolean;
  hopping?: boolean;
  scale?: number;
  onClick: () => void;
}> = ({ cx, cy, color, movable, hopping = false, scale = 1, onClick }) => (
  <g
    onClick={onClick}
    style={{
      cursor: movable ? 'pointer' : 'default',
      transform: hopping
        ? `translateY(-6px) scale(${(scale * 1.12).toFixed(2)})`
        : `translateY(0) scale(${scale.toFixed(2)})`,
      transformOrigin: `${cx}px ${cy}px`,
      transition: 'transform 140ms cubic-bezier(0.22, 1, 0.36, 1)',
    }}
  >
    {movable && (
      <circle cx={cx} cy={cy} r={CELL * 0.56} fill="none" stroke="#FEF08A" strokeWidth={3}>
        <animate attributeName="r" values={`${CELL * 0.44};${CELL * 0.62};${CELL * 0.44}`} dur="0.85s" repeatCount="indefinite" />
      </circle>
    )}
    {/* Soft drop shadow */}
    <ellipse cx={cx} cy={cy + 9} rx={hopping ? 6 : 8} ry={hopping ? 2.5 : 3.5} fill="rgba(0,0,0,0.32)" />
    {/* Pawn body */}
    <path
      d={`M ${cx - 8} ${cy + 8} Q ${cx - 6} ${cy - 2} ${cx} ${cy - 7} Q ${cx + 6} ${cy - 2} ${cx + 8} ${cy + 8} Z`}
      fill={HEX[color]}
      stroke="#0F172A"
      strokeWidth={1.6}
    />
    {/* Pawn head */}
    <circle cx={cx} cy={cy - 9} r={5.6} fill={HEX[color]} stroke="#0F172A" strokeWidth={1.6} />
    <circle cx={cx - 1.8} cy={cy - 10.8} r={1.8} fill="#FFFFFF" opacity={0.75} />
  </g>
);

export const PlayLudoPage: React.FC = () => {
  const [mode, setMode] = useState<'menu' | 'local' | 'online'>('menu');
  const [playerCount, setPlayerCount] = useState<number>(4);
  const [vsComputer, setVsComputer] = useState<boolean>(true);
  const [soundOn, setSoundOn] = useState<boolean>(true);
  const [chatOpen, setChatOpen] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 768 : true,
  );
  const [chatInput, setChatInput] = useState('');
  const [messages, setMessages] = useState<{ sender: string; text: string; time: string }[]>([]);

  const [game, setGame] = useState<GameSnapshot>(() => createInitialGame(4, true));
  const [validMoves, setValidMoves] = useState<number[]>([]);
  const [status, setStatus] = useState('Tap the glowing dice to roll!');
  const [rolling, setRolling] = useState(false);
  const [tumbleFace, setTumbleFace] = useState<number>(1);
  const [hoppingPos, setHoppingPos] = useState<{ playerId: string; tokenIndex: number; pos: number } | null>(null);

  // Online / Admin-Controlled room state
  const [onlineCode, setOnlineCode] = useState('');
  const [onlinePlayerName, setOnlinePlayerName] = useState('');
  const [onlineRoomControlled, setOnlineRoomControlled] = useState(false);
  const [onlineSessionId, setOnlineSessionId] = useState('');
  const [onlineError, setOnlineError] = useState('');
  const [onlineMyUserId, setOnlineMyUserId] = useState('');
  const [isPassAndPlayHost, setIsPassAndPlayHost] = useState(false);
  const [ws, setWs] = useState<WebSocket | null>(null);
  const [onlineState, setOnlineState] = useState<{
    status?: string;
    current_turn_player_id?: string | null;
    players: {
      id: string;
      user_id?: string | null;
      display_name: string;
      color: PlayerColor;
      is_ready?: boolean;
      tokens: { token_index: number; position: number; state: string; is_safe: boolean }[];
    }[];
    last_dice_value?: number | null;
    turn_phase?: string;
    is_controlled?: boolean;
  } | null>(null);

  const pushMsg = (sender: string, text: string) => {
    setMessages((prev) => [...prev.slice(-30), { sender, text, time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }]);
  };

  const startLocal = (count: number, ai: boolean) => {
    setPlayerCount(count);
    setVsComputer(ai);
    setGame(createInitialGame(count, ai));
    setValidMoves([]);
    setMessages([{ sender: 'System', text: `Started ${ai ? 'vs Computer' : 'Local'} match (${count} players).`, time: '' }]);
    setStatus('Red — Tap your glowing dice to roll!');
    setMode('local');
  };

  const runDiceTumble = (onDone: () => void) => {
    setRolling(true);
    playDiceRoll(soundOn);
    const interval = setInterval(() => {
      setTumbleFace(Math.floor(Math.random() * 6) + 1);
    }, 60);
    setTimeout(() => {
      clearInterval(interval);
      setRolling(false);
      onDone();
    }, 380);
  };

  const animateTokenHop = (
    playerId: string,
    tokenIndex: number,
    fromPos: number,
    toPos: number,
    onDone: () => void,
  ) => {
    if (fromPos === HOME_BASE_POSITION || toPos <= fromPos) {
      playCoinUnlock(soundOn);
      onDone();
      return;
    }
    const steps: number[] = [];
    for (let p = fromPos + 1; p <= toPos; p++) steps.push(p);
    let idx = 0;
    const stepNext = () => {
      if (idx >= steps.length) {
        setHoppingPos(null);
        onDone();
        return;
      }
      setHoppingPos({ playerId, tokenIndex, pos: steps[idx] });
      playCoinHop(soundOn, idx);
      idx += 1;
      setTimeout(stepNext, 155);
    };
    stepNext();
  };

  const handleLocalRoll = () => {
    if (rolling || hoppingPos || game.turnPhase !== 'awaiting_roll') return;
    runDiceTumble(() => {
      const dice = Math.floor(Math.random() * 6) + 1;
      const res = applyRollLocal(game, dice);
      setGame(res.next);
      setValidMoves(res.validMoves);
      setStatus(res.message);
      pushMsg('Game', res.message);
    });
  };

  const handleLocalMove = (tokenIndex: number) => {
    if (hoppingPos || game.turnPhase !== 'awaiting_move' || !validMoves.includes(tokenIndex)) return;
    const cur = game.players[game.currentPlayerIndex];
    const fromPos = cur.tokens[tokenIndex].position;
    const dice = game.lastDiceValue ?? 0;
    const toPos = fromPos === HOME_BASE_POSITION ? 0 : fromPos + dice;
    setValidMoves([]);
    animateTokenHop(cur.id, tokenIndex, fromPos, toPos, () => {
      const res = applyMoveLocal(game, tokenIndex);
      setGame(res.next);
      setStatus(res.message);
      pushMsg('Game', res.message);
      if (res.next.turnPhase === 'finished') playWin(soundOn);
      else if (res.captured) playCapture(soundOn);
      else if (toPos === FINISH_POSITION) playHome(soundOn);
    });
  };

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
        pushMsg('Game', res.message);
      }, 650);
      return () => clearTimeout(t);
    }
    if (game.turnPhase === 'awaiting_move' && validMoves.length > 0) {
      const t = setTimeout(() => {
        const res = applyMoveLocal(game, validMoves[0]);
        setGame(res.next);
        setValidMoves([]);
        setStatus(res.message);
        pushMsg('Game', res.message);
      }, 650);
      return () => clearTimeout(t);
    }
  }, [mode, game, rolling, validMoves]);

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
        setStatus(msg.payload.is_controlled ? 'Controlled room connected!' : 'Fair Play room connected!');
      } else if (msg.event === 'game.started' || msg.event === 'room.updated') {
        setOnlineError('');
        setStatus('Game started! Tap your dice!');
        pushMsg('Game', 'Match started!');
        socket.send(JSON.stringify({ event: 'state.sync_request', payload: { last_seen_seq: msg.seq } }));
      } else if (msg.event === 'dice.rolled') {
        setOnlineError('');
        setStatus(`Rolled ${msg.payload.value}!`);
        pushMsg('Dice', `Rolled ${msg.payload.value}`);
        setValidMoves(msg.payload.valid_token_indices || []);
        socket.send(JSON.stringify({ event: 'state.sync_request', payload: { last_seen_seq: msg.seq } }));
      } else if (msg.event === 'token.moved') {
        setOnlineError('');
        setValidMoves([]);
        pushMsg('Move', `Token #${msg.payload.token_index + 1} moved`);
        animateTokenHop(
          msg.payload.player_id,
          msg.payload.token_index,
          msg.payload.from_position,
          msg.payload.to_position,
          () => {
            if (msg.payload.game_finished) playWin(soundOn);
            else if (msg.payload.captured_tokens?.length) playCapture(soundOn);
            else if (msg.payload.reached_home) playHome(soundOn);
            socket.send(JSON.stringify({ event: 'state.sync_request', payload: { last_seen_seq: msg.seq } }));
          },
        );
      } else if (msg.event === 'error') {
        setOnlineError(msg.payload.message);
        setStatus(msg.payload.message);
      }
    };
    setWs(socket);
  };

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
      const meRes = await fetch(`${API_BASE}/users/me`, { headers: { Authorization: `Bearer ${auth.access_token}` } });
      if (meRes.ok) setOnlineMyUserId((await meRes.json()).id);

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
      setMessages([{ sender: 'System', text: `Local Pass & Play room ${room.room_code} ready.`, time: '' }]);
      connectRoomSocket(room.room_code, auth.access_token);
      setMode('online');
    } catch (err: unknown) {
      setOnlineError(err instanceof Error ? err.message : 'Failed to start');
      startLocal(count, false);
    }
  };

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
      const meRes = await fetch(`${API_BASE}/users/me`, { headers: { Authorization: `Bearer ${auth.access_token}` } });
      if (meRes.ok) setOnlineMyUserId((await meRes.json()).id);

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
      setMessages([{ sender: 'System', text: `Joined room ${code}.`, time: '' }]);
      connectRoomSocket(code, auth.access_token);
      setMode('online');
    } catch (err: unknown) {
      setOnlineError(err instanceof Error ? err.message : 'Connection failed');
    }
  };

  useEffect(() => () => { ws?.close(); }, [ws]);

  const rollOnline = () => {
    if (!ws || ws.readyState !== WebSocket.OPEN || rolling || hoppingPos) return;
    setOnlineError('');
    runDiceTumble(() => {
      ws.send(JSON.stringify({ event: 'dice.roll', payload: { idempotency_key: safeUUID() } }));
    });
  };

  const moveOnline = (tokenIndex: number) => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ event: 'token.move', payload: { token_index: tokenIndex } }));
  };

  const displayPlayers: { id: string; name: string; color: PlayerColor; rank?: number | null; tokens: { token_index: number; position: number }[] }[] = useMemo(() => {
    if (mode === 'online' && onlineState) {
      return onlineState.players.map((p) => ({
        id: p.id,
        name: p.display_name,
        color: p.color,
        rank: null,
        tokens: p.tokens,
      }));
    }
    return game.players;
  }, [mode, onlineState, game.players]);

  const myOnlinePlayer = mode === 'online'
    ? onlineState?.players.find((p) => p.user_id && p.user_id === onlineMyUserId)
    : undefined;
  const turnOnlinePlayer = mode === 'online'
    ? onlineState?.players.find((p) => p.id === onlineState?.current_turn_player_id)
    : undefined;
  const isMyOnlineTurn =
    mode === 'online' &&
    (isPassAndPlayHost || Boolean(myOnlinePlayer && myOnlinePlayer.id === onlineState?.current_turn_player_id));
  const currentPlayer: PlayerObj | undefined = mode === 'local' ? game.players[game.currentPlayerIndex] : undefined;
  const activeColor: PlayerColor | undefined = mode === 'online' ? turnOnlinePlayer?.color : currentPlayer?.color;
  const activeDice = mode === 'online' ? onlineState?.last_dice_value : game.lastDiceValue;
  const isFinished = mode === 'local' && game.turnPhase === 'finished';
  const canRollNow =
    mode === 'local'
      ? !rolling && game.turnPhase === 'awaiting_roll' && !currentPlayer?.isBot
      : Boolean(ws) && isMyOnlineTurn && onlineState?.turn_phase === 'awaiting_roll';

  const sendChat = (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    pushMsg(onlinePlayerName || 'You', chatInput.trim());
    setChatInput('');
  };

  const renderCornerSeat = (color: PlayerColor, align: 'left' | 'right' = 'left') => {
    const p = displayPlayers.find((pl) => pl.color === color);
    const isTurn = activeColor === color && !isFinished;
    const label = p?.name || color.toUpperCase();
    return (
      <div
        className={`flex items-center gap-2 rounded-2xl border px-2.5 py-1.5 transition ${
          align === 'right' ? 'flex-row-reverse' : 'flex-row'
        } ${
          isTurn
            ? 'border-amber-400 bg-white/15 shadow-[0_0_20px_rgba(245,158,11,0.45)] ring-2 ring-amber-300'
            : 'border-white/10 bg-black/30 opacity-60'
        }`}
      >
        <div
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 border-white text-sm font-extrabold text-white shadow"
          style={{ backgroundColor: HEX[color] }}
          title={label}
        >
          {label.slice(0, 1).toUpperCase()}
        </div>
        <button
          disabled={!isTurn || !canRollNow}
          onClick={mode === 'local' ? handleLocalRoll : rollOnline}
          className="shrink-0 transition active:scale-90 disabled:cursor-default"
          aria-label={`Roll ${color} dice`}
        >
          <DiceFace
            value={rolling && isTurn ? tumbleFace : isTurn ? activeDice : 1}
            rolling={rolling && isTurn}
            active={isTurn && canRollNow}
            size={42}
          />
        </button>
      </div>
    );
  };

  // ── MENU / LANDING ────────────────────────────────────────────────────────
  if (mode === 'menu') {
    return (
      <div className="min-h-screen p-4 text-slate-100" style={ROYAL_BG}>
        <div className="mx-auto max-w-md space-y-5 pt-6">
          <div className="text-center">
            <h1 className="text-5xl font-black tracking-tight text-amber-300 drop-shadow-[0_4px_12px_rgba(245,158,11,0.5)]">
              LUDO
            </h1>
            <p className="mt-1 text-xs font-bold uppercase tracking-[0.28em] text-amber-100/80">
              Arena • Live Multiplayer
            </p>
          </div>

          <div className="space-y-3 rounded-3xl border-2 border-amber-500/50 bg-white/95 p-5 text-slate-900 shadow-2xl">
            <h2 className="text-xs font-bold uppercase tracking-wider text-amber-700">Quick Play</h2>
            <div className="grid grid-cols-3 gap-2">
              {[2, 3, 4].map((n) => (
                <button
                  key={n}
                  onClick={() => setPlayerCount(n)}
                  className={`rounded-xl border-2 py-2 text-sm font-bold ${
                    playerCount === n
                      ? 'border-amber-500 bg-amber-500 text-white'
                      : 'border-slate-200 bg-slate-50 text-slate-600'
                  }`}
                >
                  {n} Players
                </button>
              ))}
            </div>
            <button
              onClick={() => startLocal(playerCount, true)}
              className="w-full rounded-xl bg-gradient-to-r from-amber-500 to-orange-600 py-3.5 text-sm font-extrabold text-white shadow-lg hover:brightness-110"
            >
              Play vs Computer
            </button>
            <button
              onClick={() => startPassAndPlayAdminControlled(playerCount)}
              className="flex w-full items-center justify-center gap-2 rounded-xl border-2 border-slate-200 bg-slate-900 py-3 text-sm font-bold text-white hover:bg-slate-800"
            >
              <Users className="h-4 w-4 text-amber-400" /> Local Pass & Play (Admin Controlled)
            </button>
          </div>

          <form onSubmit={joinOnlineRoom} className="space-y-3 rounded-3xl border-2 border-amber-500/40 bg-slate-950/75 p-5 backdrop-blur shadow-2xl">
            <div className="flex items-center gap-2">
              <Wifi className="h-4 w-4 text-amber-400" />
              <h2 className="text-xs font-bold uppercase tracking-wider text-amber-200">Join Room Code</h2>
            </div>
            <input
              value={onlinePlayerName}
              onChange={(e) => setOnlinePlayerName(e.target.value)}
              placeholder="Your player name"
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2.5 text-sm text-white focus:border-amber-400 focus:outline-none"
            />
            <input
              value={onlineCode}
              onChange={(e) => setOnlineCode(e.target.value.toUpperCase())}
              maxLength={6}
              required
              placeholder="6-Char Code (e.g. 8Z9VS2)"
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2.5 font-mono text-sm uppercase text-white focus:border-amber-400 focus:outline-none"
            />
            {onlineError && <p className="text-xs text-rose-300">{onlineError}</p>}
            <button type="submit" className="w-full rounded-xl bg-amber-500 py-3 text-sm font-extrabold text-slate-950 hover:bg-amber-400">
              Join Room
            </button>
          </form>

          <div className="text-center">
            <a href="/" className="text-xs font-semibold text-amber-200/80 hover:text-amber-200">
              Open Admin Panel →
            </a>
          </div>
        </div>
      </div>
    );
  }

  // ── WAITING LOBBY (matches reference Waiting-for-Host card!) ──────────────
  if (mode === 'online' && !onlineSessionId) {
    return (
      <div className="relative flex min-h-screen items-center justify-center p-4 text-slate-900" style={ROYAL_BG}>
        <div className="w-full max-w-md rounded-3xl border-[3px] border-orange-500 bg-white/95 p-8 text-center shadow-2xl">
          <div className="mb-3 flex justify-center gap-2">
            <span className="h-3 w-3 animate-bounce rounded-full bg-orange-500" />
            <span className="h-3 w-3 animate-bounce rounded-full bg-orange-500 [animation-delay:150ms]" />
            <span className="h-3 w-3 animate-bounce rounded-full bg-orange-500 [animation-delay:300ms]" />
          </div>
          <h2 className="text-2xl font-black tracking-tight text-slate-900">WAITING FOR HOST</h2>
          <p className="mt-1 text-sm text-slate-500">to start room <span className="font-mono font-bold text-orange-600">{onlineCode}</span></p>
          <div className="mx-auto mt-6 h-12 w-12 animate-spin rounded-full border-4 border-orange-200 border-t-orange-500" />

          <div className="mt-6 rounded-2xl border-2 border-orange-400 bg-white p-4 text-left">
            <h3 className="mb-2 border-b border-orange-200 pb-1.5 text-center text-sm font-bold text-slate-800">
              Joined Players ({displayPlayers.length}/4)
            </h3>
            <div className="space-y-2">
              {[0, 1, 2, 3].map((idx) => {
                const pl = displayPlayers[idx];
                return pl ? (
                  <div key={pl.id} className="flex items-center gap-3 rounded-xl bg-slate-50 px-3 py-2">
                    <span
                      className="flex h-8 w-8 items-center justify-center rounded-full text-xs font-extrabold text-white"
                      style={{ backgroundColor: HEX[pl.color] }}
                    >
                      {pl.name[0]?.toUpperCase()}
                    </span>
                    <div>
                      <div className="text-sm font-bold text-slate-800">{pl.name}</div>
                      <div className="text-xs font-semibold text-emerald-600">✓ Ready</div>
                    </div>
                  </div>
                ) : (
                  <div key={idx} className="flex items-center gap-3 rounded-xl border border-dashed border-slate-300 px-3 py-2 text-xs text-slate-400">
                    <span className="flex h-8 w-8 items-center justify-center rounded-full border border-dashed border-slate-300">?</span>
                    Waiting for player...
                  </div>
                );
              })}
            </div>
          </div>
          <button
            onClick={() => { ws?.close(); setMode('menu'); }}
            className="mt-5 text-xs font-semibold text-slate-500 hover:text-slate-800"
          >
            ← Leave Lobby
          </button>
        </div>
      </div>
    );
  }

  // ── LIVE GAME BOARD ───────────────────────────────────────────────────────
  return (
    <div className="flex min-h-screen text-slate-100" style={ROYAL_BG}>
      {/* Main Arena */}
      <div className="flex flex-1 flex-col items-center justify-between p-2 sm:p-4">
        {/* Top Bar */}
        <div className="flex w-full max-w-[660px] items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <button
              onClick={() => { ws?.close(); setIsPassAndPlayHost(false); setMode('menu'); }}
              className="inline-flex items-center gap-1 rounded-xl bg-black/40 px-3 py-1.5 text-xs font-bold text-rose-300 hover:bg-black/60"
            >
              <LogOut className="h-4 w-4" /> Exit
            </button>
            <span className="text-lg font-black tracking-tight text-amber-300">LUDO</span>
          </div>
          <div className="flex items-center gap-1.5">
            {mode === 'online' && onlineRoomControlled && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/70 bg-amber-500/25 px-2.5 py-1 text-[10px] font-bold text-amber-200">
                <Shield className="h-3 w-3" /> CONTROLLED {onlineCode ? `• ${onlineCode}` : ''}
              </span>
            )}
            <button onClick={() => setSoundOn(!soundOn)} className="rounded-lg bg-black/40 p-2 text-amber-100" aria-label="Toggle sound">
              {soundOn ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
            </button>
            {mode === 'local' && (
              <button onClick={() => startLocal(playerCount, vsComputer)} className="rounded-lg bg-black/40 p-2 text-amber-100" aria-label="Restart">
                <RotateCcw className="h-4 w-4" />
              </button>
            )}
            <button onClick={() => setChatOpen((o) => !o)} className="rounded-lg bg-orange-500 p-2 text-white md:hidden" aria-label="Toggle chat">
              <MessageSquare className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Top Seats right above Red (left) & Green (right) yards */}
        <div className="flex w-full max-w-[460px] flex-col gap-2 my-1">
          <div className="flex items-center justify-between gap-2">
            {renderCornerSeat('red', 'left')}
            {renderCornerSeat('green', 'right')}
          </div>

          {/* Exact Classic 15x15 Ludo Board */}
          <div className="w-full">
            <svg
              viewBox={`0 0 ${BOARD_PX} ${BOARD_PX}`}
              className="w-full rounded-xl border-[3px] border-slate-900 bg-white shadow-[0_16px_48px_rgba(0,0,0,0.55)]"
            >
              {/* 4 Solid Colored Yards */}
              <rect x={0} y={0} width={CELL * 6} height={CELL * 6} fill={HEX.red} stroke="#0F172A" strokeWidth={1.5} />
              <rect x={CELL * 9} y={0} width={CELL * 6} height={CELL * 6} fill={HEX.green} stroke="#0F172A" strokeWidth={1.5} />
              <rect x={CELL * 9} y={CELL * 9} width={CELL * 6} height={CELL * 6} fill={HEX.yellow} stroke="#0F172A" strokeWidth={1.5} />
              <rect x={0} y={CELL * 9} width={CELL * 6} height={CELL * 6} fill={HEX.blue} stroke="#0F172A" strokeWidth={1.5} />

              {/* 4 Crisp White Circular Token Slots inside each yard */}
              {(Object.keys(BASE_SPOTS) as PlayerColor[]).map((c) =>
                BASE_SPOTS[c].map(([bx, by], i) => (
                  <circle
                    key={`slot-${c}-${i}`}
                    cx={bx * CELL + CELL / 2}
                    cy={by * CELL + CELL / 2}
                    r={CELL * 0.68}
                    fill="#FFFFFF"
                    stroke={HEX_DARK[c]}
                    strokeWidth={2}
                  />
                )),
              )}

              {/* Outer Track Squares */}
              {TRACK_CELLS.map(([gx, gy], idx) => {
                const fill =
                  idx === 0 ? HEX.red : idx === 13 ? HEX.green : idx === 26 ? HEX.yellow : idx === 39 ? HEX.blue : '#FFFFFF';
                return (
                  <g key={idx}>
                    <rect x={gx * CELL} y={gy * CELL} width={CELL} height={CELL} fill={fill} stroke="#0F172A" strokeWidth={1} />
                    {SAFE_STARS.has(idx) && (
                      <text
                        x={gx * CELL + CELL / 2}
                        y={gy * CELL + CELL * 0.72}
                        textAnchor="middle"
                        fontSize={18}
                        fill={fill === '#FFFFFF' ? '#475569' : '#0F172A'}
                      >
                        ☆
                      </text>
                    )}
                  </g>
                );
              })}

              {/* Colored Home Columns */}
              {(Object.keys(HOME_PATHS) as PlayerColor[]).map((color) =>
                HOME_PATHS[color].map(([gx, gy], i) => (
                  <rect
                    key={`${color}-${i}`}
                    x={gx * CELL}
                    y={gy * CELL}
                    width={CELL}
                    height={CELL}
                    fill={HEX[color]}
                    stroke="#0F172A"
                    strokeWidth={1}
                  />
                )),
              )}

              {/* 4-Color Center Finish Triangles */}
              <polygon points={`${6 * CELL},${6 * CELL} ${9 * CELL},${6 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.green} stroke="#0F172A" strokeWidth={1.2} />
              <polygon points={`${9 * CELL},${6 * CELL} ${9 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.yellow} stroke="#0F172A" strokeWidth={1.2} />
              <polygon points={`${6 * CELL},${9 * CELL} ${9 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.blue} stroke="#0F172A" strokeWidth={1.2} />
              <polygon points={`${6 * CELL},${6 * CELL} ${6 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.red} stroke="#0F172A" strokeWidth={1.2} />

              {/* Winner Crown Badge on finished yard */}
              {displayPlayers.map((p) => {
                if (!p.rank) return null;
                const center: Record<PlayerColor, [number, number]> = {
                  red: [CELL * 3, CELL * 3],
                  green: [CELL * 12, CELL * 3],
                  yellow: [CELL * 12, CELL * 12],
                  blue: [CELL * 3, CELL * 12],
                };
                const [cx, cy] = center[p.color];
                return (
                  <g key={`crown-${p.id}`}>
                    <text x={cx} y={cy + 8} textAnchor="middle" fontSize={44}>👑</text>
                    <text x={cx} y={cy + 26} textAnchor="middle" fontSize={18} fontWeight="bold" fill="#0F172A">
                      #{p.rank}
                    </text>
                  </g>
                );
              })}

              {/* Pawn-Shaped Tokens (auto-separated when multiple coins share a square) */}
              {(() => {
                type DrawItem = {
                  key: string;
                  playerId: string;
                  color: PlayerColor;
                  tokenIndex: number;
                  gx: number;
                  gy: number;
                  isHopping: boolean;
                  movable: boolean;
                };
                const groups = new Map<string, DrawItem[]>();
                for (const p of displayPlayers) {
                  const isActiveTurn =
                    mode === 'online'
                      ? onlineState?.current_turn_player_id === p.id
                      : currentPlayer?.id === p.id;
                  for (const t of p.tokens) {
                    const isHopping =
                      hoppingPos?.playerId === p.id && hoppingPos?.tokenIndex === t.token_index;
                    const displayPos = isHopping ? hoppingPos.pos : t.position;
                    const [gx, gy] = getTokenCell(p.color, t.token_index, displayPos);
                    const cellKey = `${gx.toFixed(1)},${gy.toFixed(1)}`;
                    const item: DrawItem = {
                      key: `${p.id}-${t.token_index}`,
                      playerId: p.id,
                      color: p.color,
                      tokenIndex: t.token_index,
                      gx,
                      gy,
                      isHopping,
                      movable: isActiveTurn && validMoves.includes(t.token_index),
                    };
                    const arr = groups.get(cellKey);
                    if (arr) arr.push(item);
                    else groups.set(cellKey, [item]);
                  }
                }
                const nodes: React.ReactNode[] = [];
                groups.forEach((items) => {
                  items.forEach((item, i) => {
                    const [ox, oy, sc] = stackOffset(i, items.length);
                    const cx = item.gx * CELL + CELL / 2 + ox;
                    const cy = item.gy * CELL + CELL / 2 + oy;
                    nodes.push(
                      <PawnToken
                        key={item.key}
                        cx={cx}
                        cy={cy}
                        color={item.color}
                        movable={item.movable}
                        hopping={item.isHopping}
                        scale={sc}
                        onClick={() => {
                          if (!item.movable) return;
                          if (mode === 'local') handleLocalMove(item.tokenIndex);
                          else moveOnline(item.tokenIndex);
                        }}
                      />,
                    );
                  });
                });
                return nodes;
              })()}
            </svg>
          </div>

          {/* Bottom Seats right below Blue (left) & Yellow (right) yards */}
          <div className="flex items-center justify-between gap-2">
            {renderCornerSeat('blue', 'left')}
            {renderCornerSeat('yellow', 'right')}
          </div>
        </div>

        {/* Bottom Status Bar */}
        <div className="flex w-full max-w-[460px] items-center justify-between gap-3 rounded-2xl border border-amber-500/40 bg-slate-950/80 px-4 py-2.5 backdrop-blur shadow-xl">
          <div className="min-w-0 flex-1">
            {activeColor && (
              <span
                className="inline-block rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white"
                style={{ backgroundColor: HEX[activeColor] }}
              >
                {isFinished
                  ? 'Game Over'
                  : isPassAndPlayHost || mode === 'local'
                    ? `Turn: ${activeColor}`
                    : isMyOnlineTurn
                      ? `Your Turn (${activeColor})`
                      : `Turn: ${activeColor}`}
              </span>
            )}
            <p className={`mt-0.5 truncate text-sm ${onlineError ? 'text-rose-300' : 'text-amber-50'}`}>
              {isFinished ? `Winner: ${game.players.find((p) => p.id === game.rankings[0])?.name}` : onlineError || status}
            </p>
          </div>
          {isFinished && (
            <button
              onClick={() => startLocal(playerCount, vsComputer)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500 px-4 py-2 text-sm font-extrabold text-slate-950"
            >
              <Trophy className="h-4 w-4" /> Play Again
            </button>
          )}
        </div>
      </div>

      {/* Right Chat / Live Feed Sidebar (matches reference!) */}
      <aside className={`${chatOpen ? 'flex' : 'hidden'} w-72 flex-col border-l-2 border-orange-500 bg-[#0f172a]`}>
        <div className="flex items-center justify-between bg-orange-500 px-4 py-2.5 text-sm font-extrabold text-white">
          <span>Match Chat & Feed</span>
          <button onClick={() => setChatOpen(false)} aria-label="Close chat">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 space-y-2 overflow-y-auto p-3 text-sm">
          {messages.length === 0 ? (
            <p className="pt-8 text-center text-xs text-slate-400">There are no messages yet</p>
          ) : (
            messages.map((m, i) => (
              <div key={i} className="rounded-lg bg-slate-800/80 px-3 py-2">
                <div className="flex justify-between text-[10px] font-bold text-amber-400">
                  <span>{m.sender}</span>
                  <span className="text-slate-500">{m.time}</span>
                </div>
                <div className="mt-0.5 text-xs text-slate-100">{m.text}</div>
              </div>
            ))
          )}
        </div>
        <form onSubmit={sendChat} className="flex items-center gap-2 border-t border-orange-500/50 p-2.5">
          <input
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            placeholder="Type a message..."
            className="flex-1 rounded-xl border border-orange-500/60 bg-slate-900 px-3 py-2 text-xs text-white focus:outline-none"
          />
          <button type="submit" className="rounded-xl bg-orange-500 p-2 text-white hover:bg-orange-400" aria-label="Send message">
            <Send className="h-4 w-4" />
          </button>
        </form>
      </aside>
    </div>
  );
};
