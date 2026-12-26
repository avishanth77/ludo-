export type PlayerColor = 'red' | 'green' | 'yellow' | 'blue';
export type TokenStateName = 'home_base' | 'active' | 'home_path' | 'finished';
export type TurnPhase = 'awaiting_roll' | 'awaiting_move' | 'finished';

export const COLORS: PlayerColor[] = ['red', 'green', 'yellow', 'blue'];
export const TRACK_LENGTH = 52;
export const HOME_BASE_POSITION = -1;
export const HOME_PATH_START = 52;
export const FINISH_POSITION = 57;

export const START_OFFSETS: Record<PlayerColor, number> = {
  red: 0,
  green: 13,
  yellow: 26,
  blue: 39,
};

export const SAFE_GLOBAL_SQUARES = new Set([0, 8, 13, 21, 26, 34, 39, 47]);

export function toGlobalSquare(color: PlayerColor, rel: number): number | null {
  if (rel < 0 || rel >= HOME_PATH_START) return null;
  return (START_OFFSETS[color] + rel) % TRACK_LENGTH;
}

export function isPositionSafe(color: PlayerColor, pos: number): boolean {
  if (pos === HOME_BASE_POSITION || pos >= HOME_PATH_START) return true;
  const g = toGlobalSquare(color, pos);
  return g !== null && SAFE_GLOBAL_SQUARES.has(g);
}

export function positionToState(pos: number): TokenStateName {
  if (pos === HOME_BASE_POSITION) return 'home_base';
  if (pos < HOME_PATH_START) return 'active';
  if (pos < FINISH_POSITION) return 'home_path';
  return 'finished';
}

export interface TokenObj {
  token_index: number;
  position: number;
  state: TokenStateName;
  is_safe: boolean;
}

export interface PlayerObj {
  id: string;
  name: string;
  color: PlayerColor;
  isBot: boolean;
  rank: number | null;
  captures: number;
  tokens: TokenObj[];
}

export interface GameSnapshot {
  players: PlayerObj[];
  currentPlayerIndex: number;
  turnNumber: number;
  turnPhase: TurnPhase;
  lastDiceValue: number | null;
  consecutiveSixes: number;
  rankings: string[];
}

export function createInitialGame(playerCount: number, vsComputer: boolean): GameSnapshot {
  const activeColors: PlayerColor[] =
    playerCount === 2 ? ['red', 'yellow'] : COLORS.slice(0, playerCount);
  const players: PlayerObj[] = activeColors.map((color, idx) => ({
    id: `p-${idx}`,
    name: idx === 0 ? 'Red (You)' : vsComputer ? `AI ${color.toUpperCase()}` : color.toUpperCase(),
    color,
    isBot: vsComputer && idx > 0,
    rank: null,
    captures: 0,
    tokens: [0, 1, 2, 3].map((t) => ({
      token_index: t,
      position: HOME_BASE_POSITION,
      state: 'home_base',
      is_safe: true,
    })),
  }));
  return {
    players,
    currentPlayerIndex: 0,
    turnNumber: 1,
    turnPhase: 'awaiting_roll',
    lastDiceValue: null,
    consecutiveSixes: 0,
    rankings: [],
  };
}

export function computeTarget(pos: number, dice: number): number | null {
  if (pos === FINISH_POSITION) return null;
  if (pos === HOME_BASE_POSITION) return dice === 6 ? 0 : null;
  const target = pos + dice;
  return target > FINISH_POSITION ? null : target;
}

export function getValidMoves(player: PlayerObj, dice: number): number[] {
  return player.tokens
    .filter((t) => computeTarget(t.position, dice) !== null)
    .map((t) => t.token_index);
}

function advanceTurn(s: GameSnapshot): void {
  const n = s.players.length;
  for (let o = 1; o <= n; o++) {
    const idx = (s.currentPlayerIndex + o) % n;
    if (s.players[idx].rank === null) {
      s.currentPlayerIndex = idx;
      s.turnNumber += 1;
      s.turnPhase = 'awaiting_roll';
      return;
    }
  }
  s.turnPhase = 'finished';
}

export function cloneSnapshot(s: GameSnapshot): GameSnapshot {
  return {
    ...s,
    rankings: [...s.rankings],
    players: s.players.map((p) => ({
      ...p,
      tokens: p.tokens.map((t) => ({ ...t })),
    })),
  };
}

export function applyRollLocal(
  prev: GameSnapshot,
  dice: number,
): { next: GameSnapshot; validMoves: number[]; message: string } {
  const s = cloneSnapshot(prev);
  const current = s.players[s.currentPlayerIndex];
  s.lastDiceValue = dice;
  s.consecutiveSixes = dice === 6 ? s.consecutiveSixes + 1 : 0;

  if (s.consecutiveSixes >= 3) {
    s.consecutiveSixes = 0;
    s.lastDiceValue = null;
    advanceTurn(s);
    return {
      next: s,
      validMoves: [],
      message: `${current.name} rolled three 6s — turn forfeited!`,
    };
  }

  const valid = getValidMoves(current, dice);
  if (valid.length === 0) {
    s.consecutiveSixes = 0;
    advanceTurn(s);
    return {
      next: s,
      validMoves: [],
      message: `${current.name} rolled ${dice} — no legal moves.`,
    };
  }

  s.turnPhase = 'awaiting_move';
  return {
    next: s,
    validMoves: valid,
    message: `${current.name} rolled ${dice}! Tap a glowing token.`,
  };
}

export function applyMoveLocal(
  prev: GameSnapshot,
  tokenIndex: number,
): { next: GameSnapshot; captured: boolean; extraTurn: boolean; message: string } {
  const s = cloneSnapshot(prev);
  const current = s.players[s.currentPlayerIndex];
  const dice = s.lastDiceValue ?? 0;
  const tok = current.tokens[tokenIndex];
  const target = computeTarget(tok.position, dice);
  if (target === null) {
    return { next: prev, captured: false, extraTurn: false, message: 'Illegal move.' };
  }

  tok.position = target;
  tok.state = positionToState(target);
  tok.is_safe = isPositionSafe(current.color, target);

  let captured = false;
  const gDest = toGlobalSquare(current.color, target);
  if (gDest !== null && !tok.is_safe) {
    for (const other of s.players) {
      if (other.id === current.id) continue;
      for (const ot of other.tokens) {
        if (ot.state === 'active' && !ot.is_safe && toGlobalSquare(other.color, ot.position) === gDest) {
          ot.position = HOME_BASE_POSITION;
          ot.state = 'home_base';
          ot.is_safe = true;
          current.captures += 1;
          captured = true;
        }
      }
    }
  }

  const reachedHome = tok.state === 'finished';
  if (current.tokens.every((t) => t.state === 'finished') && current.rank === null) {
    current.rank = s.rankings.length + 1;
    s.rankings.push(current.id);
  }

  const unfinished = s.players.filter((p) => p.rank === null);
  if (unfinished.length <= 1) {
    if (unfinished.length === 1) {
      unfinished[0].rank = s.rankings.length + 1;
      s.rankings.push(unfinished[0].id);
    }
    s.turnPhase = 'finished';
    return {
      next: s,
      captured,
      extraTurn: false,
      message: `${current.name} wins!`,
    };
  }

  const extraTurn = !current.rank && (dice === 6 || captured || reachedHome);
  s.lastDiceValue = null;
  if (extraTurn) {
    s.turnPhase = 'awaiting_roll';
    s.turnNumber += 1;
  } else {
    s.consecutiveSixes = 0;
    advanceTurn(s);
  }

  const reason = captured ? 'Captured opponent! Extra turn!' : reachedHome ? 'Token reached home! Extra turn!' : dice === 6 ? 'Rolled 6! Roll again.' : `Next turn: ${s.players[s.currentPlayerIndex].name}`;
  return { next: s, captured, extraTurn, message: reason };
}
