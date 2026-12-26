import React from 'react';
import { LivePlayer } from './api';

const COLOR_MAP: Record<string, string> = {
  red: '#DC2626',
  green: '#16A34A',
  yellow: '#CA8A04',
  blue: '#2563EB',
};

function tokenCoords(color: string, tokenIndex: number, position: number): [number, number] {
  if (position < 0) {
    const base: Record<string, [number, number]> = {
      red: [60, 60],
      green: [240, 60],
      yellow: [240, 240],
      blue: [60, 240],
    };
    const [bx, by] = base[color] || [60, 60];
    return [bx + (tokenIndex % 2) * 32 - 16, by + Math.floor(tokenIndex / 2) * 32 - 16];
  }
  if (position >= 57) return [150, 150];
  if (position < 52) {
    const offsets: Record<string, number> = { red: 0, green: 13, yellow: 26, blue: 39 };
    const globalSq = ((offsets[color] ?? 0) + position) % 52;
    const angle = (globalSq / 52) * Math.PI * 2;
    return [150 + Math.cos(angle) * 104, 150 + Math.sin(angle) * 104];
  }
  const step = (position - 51) / 6;
  const angles: Record<string, number> = { red: Math.PI, green: -Math.PI / 2, yellow: 0, blue: Math.PI / 2 };
  const angle = angles[color] ?? 0;
  const r = 104 * (1 - step) + 18;
  return [150 + Math.cos(angle) * r, 150 + Math.sin(angle) * r];
}

export const LiveLudoBoard: React.FC<{
  players: LivePlayer[];
  currentTurnPlayerId?: string | null;
}> = ({ players, currentTurnPlayerId }) => {
  return (
    <svg viewBox="0 0 300 300" className="w-full max-w-[360px] mx-auto rounded-xl border border-slate-700 bg-slate-100 shadow-lg">
      {/* 4 corner yards */}
      <rect x="0" y="0" width="120" height="120" fill="#DC2626" opacity="0.9" />
      <rect x="18" y="18" width="84" height="84" rx="10" fill="#F8FAFC" />

      <rect x="180" y="0" width="120" height="120" fill="#16A34A" opacity="0.9" />
      <rect x="198" y="18" width="84" height="84" rx="10" fill="#F8FAFC" />

      <rect x="180" y="180" width="120" height="120" fill="#CA8A04" opacity="0.9" />
      <rect x="198" y="198" width="84" height="84" rx="10" fill="#F8FAFC" />

      <rect x="0" y="180" width="120" height="120" fill="#2563EB" opacity="0.9" />
      <rect x="18" y="198" width="84" height="84" rx="10" fill="#F8FAFC" />

      {/* Center finish */}
      <rect x="120" y="120" width="60" height="60" fill="#1E293B" />
      <circle cx="150" cy="150" r="14" fill="#F59E0B" />

      {/* Track ring guide */}
      <circle cx="150" cy="150" r="104" fill="none" stroke="#94A3B8" strokeWidth="18" opacity="0.25" />

      {/* Tokens */}
      {players.map((p) => {
        const isTurn = p.id === currentTurnPlayerId;
        return p.tokens.map((t) => {
          const [cx, cy] = tokenCoords(p.color, t.token_index, t.position);
          return (
            <g key={`${p.id}-${t.token_index}`}>
              {isTurn && <circle cx={cx} cy={cy} r="10" fill="none" stroke="#FFFFFF" strokeWidth="2.5" />}
              <circle cx={cx} cy={cy} r="7.5" fill={COLOR_MAP[p.color]} stroke="#0F172A" strokeWidth="1.5" />
            </g>
          );
        });
      })}
    </svg>
  );
};
