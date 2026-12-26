import React from 'react';
import { LivePlayer } from './api';

type LudoColor = 'red' | 'green' | 'yellow' | 'blue';

const HEX: Record<LudoColor, string> = {
  red: '#DC2626',
  green: '#16A34A',
  yellow: '#CA8A04',
  blue: '#2563EB',
};

const START_OFFSETS: Record<LudoColor, number> = {
  red: 0,
  green: 13,
  yellow: 26,
  blue: 39,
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

const HOME_PATHS: Record<LudoColor, [number, number][]> = {
  red: [[1, 7], [2, 7], [3, 7], [4, 7], [5, 7]],
  green: [[7, 1], [7, 2], [7, 3], [7, 4], [7, 5]],
  yellow: [[13, 7], [12, 7], [11, 7], [10, 7], [9, 7]],
  blue: [[7, 13], [7, 12], [7, 11], [7, 10], [7, 9]],
};

const BASE_SPOTS: Record<LudoColor, [number, number][]> = {
  red: [[1.8, 1.8], [3.8, 1.8], [1.8, 3.8], [3.8, 3.8]],
  green: [[10.8, 1.8], [12.8, 1.8], [10.8, 3.8], [12.8, 3.8]],
  yellow: [[10.8, 10.8], [12.8, 10.8], [10.8, 12.8], [12.8, 12.8]],
  blue: [[1.8, 10.8], [3.8, 10.8], [1.8, 12.8], [3.8, 12.8]],
};

const SAFE_STARS = new Set([0, 8, 13, 21, 26, 34, 39, 47]);
const CELL = 24;
const BOARD_PX = CELL * 15;

function tokenCell(color: LudoColor, tokenIndex: number, position: number): [number, number] {
  if (position < 0) return BASE_SPOTS[color][tokenIndex];
  if (position >= 57) {
    const centers: Record<LudoColor, [number, number]> = {
      red: [6.4, 7],
      green: [7, 6.4],
      yellow: [7.6, 7],
      blue: [7, 7.6],
    };
    return centers[color];
  }
  if (position >= 52) {
    return HOME_PATHS[color][Math.min(position - 52, 4)];
  }
  const g = (START_OFFSETS[color] + position) % 52;
  return TRACK_CELLS[g];
}

export const LiveLudoBoard: React.FC<{
  players: LivePlayer[];
  currentTurnPlayerId?: string | null;
}> = ({ players, currentTurnPlayerId }) => {
  return (
    <svg
      viewBox={`0 0 ${BOARD_PX} ${BOARD_PX}`}
      className="mx-auto w-full max-w-[380px] rounded-2xl border-2 border-slate-700 bg-slate-100 shadow-2xl"
    >
      {/* 4 Corner Yards */}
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
        const fill =
          idx === 0 ? HEX.red : idx === 13 ? HEX.green : idx === 26 ? HEX.yellow : idx === 39 ? HEX.blue : '#FFFFFF';
        return (
          <g key={idx}>
            <rect x={gx * CELL} y={gy * CELL} width={CELL} height={CELL} fill={fill} stroke="#CBD5E1" strokeWidth={0.8} />
            {SAFE_STARS.has(idx) && (
              <text
                x={gx * CELL + CELL / 2}
                y={gy * CELL + CELL * 0.7}
                textAnchor="middle"
                fontSize={12}
                fill={fill === '#FFFFFF' ? '#64748B' : '#FFFFFF'}
              >
                ★
              </text>
            )}
          </g>
        );
      })}

      {/* Colored Home Columns */}
      {(Object.keys(HOME_PATHS) as LudoColor[]).map((color) =>
        HOME_PATHS[color].map(([gx, gy], i) => (
          <rect
            key={`${color}-${i}`}
            x={gx * CELL}
            y={gy * CELL}
            width={CELL}
            height={CELL}
            fill={HEX[color]}
            opacity={0.85}
            stroke="#E2E8F0"
            strokeWidth={0.8}
          />
        )),
      )}

      {/* Center Finish Triangles */}
      <polygon points={`${6 * CELL},${6 * CELL} ${9 * CELL},${6 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.green} />
      <polygon points={`${9 * CELL},${6 * CELL} ${9 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.yellow} />
      <polygon points={`${6 * CELL},${9 * CELL} ${9 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.blue} />
      <polygon points={`${6 * CELL},${6 * CELL} ${6 * CELL},${9 * CELL} ${7.5 * CELL},${7.5 * CELL}`} fill={HEX.red} />

      {/* Base circles */}
      {(Object.keys(BASE_SPOTS) as LudoColor[]).map((c) =>
        BASE_SPOTS[c].map(([bx, by], i) => (
          <circle key={`bs-${c}-${i}`} cx={bx * CELL + CELL / 2} cy={by * CELL + CELL / 2} r={CELL * 0.55} fill={HEX[c]} opacity={0.18} />
        )),
      )}

      {/* Live Tokens */}
      {players.map((p) => {
        const isTurn = p.id === currentTurnPlayerId;
        return p.tokens.map((t) => {
          const [gx, gy] = tokenCell(p.color, t.token_index, t.position);
          const cx = gx * CELL + CELL / 2;
          const cy = gy * CELL + CELL / 2;
          return (
            <g key={`${p.id}-${t.token_index}`}>
              {isTurn && <circle cx={cx} cy={cy} r={CELL * 0.56} fill="none" stroke="#FFFFFF" strokeWidth={2.5} />}
              <circle cx={cx} cy={cy} r={CELL * 0.4} fill={HEX[p.color]} stroke="#0F172A" strokeWidth={1.8} />
              <circle cx={cx - 2} cy={cy - 2} r={CELL * 0.13} fill="#FFFFFF" opacity={0.55} />
            </g>
          );
        });
      })}
    </svg>
  );
};
