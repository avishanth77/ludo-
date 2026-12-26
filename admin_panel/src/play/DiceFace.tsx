import React from 'react';

const PIPS: Record<number, [number, number][]> = {
  1: [[50, 50]],
  2: [[28, 28], [72, 72]],
  3: [[28, 28], [50, 50], [72, 72]],
  4: [[28, 28], [72, 28], [28, 72], [72, 72]],
  5: [[28, 28], [72, 28], [50, 50], [28, 72], [72, 72]],
  6: [[28, 24], [72, 24], [28, 50], [72, 50], [28, 76], [72, 76]],
};

export const DiceFace: React.FC<{
  value: number | null | undefined;
  rolling?: boolean;
  active?: boolean;
  size?: number;
}> = ({ value, rolling = false, active = false, size = 44 }) => {
  const num = value && value >= 1 && value <= 6 ? value : 1;
  const pips = PIPS[num] || PIPS[1];

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      className={`rounded-xl shadow-md transition-transform ${
        rolling ? 'animate-spin' : active ? 'scale-105' : 'opacity-65'
      }`}
    >
      <rect
        x="4"
        y="4"
        width="92"
        height="92"
        rx="18"
        fill={active ? '#FFFFFF' : '#E2E8F0'}
        stroke={active ? '#F59E0B' : '#475569'}
        strokeWidth={active ? '6' : '4'}
      />
      {pips.map(([cx, cy], i) => (
        <circle key={i} cx={cx} cy={cy} r="9.5" fill={num === 1 || num === 6 ? '#DC2626' : '#0F172A'} />
      ))}
    </svg>
  );
};
