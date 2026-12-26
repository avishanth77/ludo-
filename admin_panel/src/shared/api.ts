const DEFAULT_HOST = typeof window !== 'undefined' ? window.location.hostname : 'localhost';
export const API_BASE = import.meta.env.VITE_API_BASE_URL || `http://${DEFAULT_HOST}:8000/api/v1`;
export const WS_BASE = import.meta.env.VITE_WS_BASE_URL || `ws://${DEFAULT_HOST}:8000`;

export function safeUUID(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

const TOKEN_KEY = 'ludo_admin_access_token';

export function getAccessToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setAccessToken(token: string | null): void {
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  const token = getAccessToken();
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || data.title || `Request failed (${res.status})`);
  }
  return data as T;
}

export interface AdminUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  is_superadmin: boolean;
  roles: string[];
  permissions: string[];
}

export interface DashboardStats {
  total_players: number;
  online_players: number;
  active_games: number;
  completed_games: number;
  controlled_rooms: number;
  total_dice_rolls: number;
  remote_dice_commands: number;
}

export interface RoomItem {
  id: string;
  room_code: string;
  name: string;
  mode: string;
  status: string;
  max_players: number;
  remote_control_enabled: boolean;
  created_at: string;
}

export interface LivePlayer {
  id: string;
  display_name: string;
  color: 'red' | 'green' | 'yellow' | 'blue';
  seat_index: number;
  is_connected: boolean;
  tokens: { token_index: number; position: number; state: string; is_safe: boolean }[];
}

export interface DiceCommandItem {
  id: string;
  target_player_id: string;
  forced_value: number;
  sequence_order: number;
  status: string;
  created_at: string;
}

export interface LiveRoomState {
  room_id: string;
  room_code: string;
  room_mode: string;
  room_status: string;
  is_controlled: boolean;
  remote_control_enabled: boolean;
  session_id?: string | null;
  current_turn_player_id?: string | null;
  current_turn_number?: number;
  turn_phase?: string;
  last_dice_value?: number | null;
  players: LivePlayer[];
  pending_commands: DiceCommandItem[];
  recent_rolls: {
    id: string;
    player_id: string;
    value: number;
    source: string;
    turn_number: number;
    rolled_at: string;
  }[];
}
