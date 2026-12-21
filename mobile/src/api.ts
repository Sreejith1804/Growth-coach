import * as SecureStore from 'expo-secure-store';

const BASE = process.env.EXPO_PUBLIC_API_URL ?? '';
export type Session = { id: number; activity: string; started_at: string; ended_at: string | null };
export type Plan = { day: string; priorities: { text: string; done: boolean }[]; score: number | null; note: string | null };
type Tokens = { access_token: string; refresh_token: string };

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}
let onSignOut = () => {};
export const setOnSignOut = (fn: () => void) => { onSignOut = fn; };
export const hasSession = async () => !!(await SecureStore.getItemAsync('refresh'));

async function save(t: Tokens) {
  await SecureStore.setItemAsync('access', t.access_token);
  await SecureStore.setItemAsync('refresh', t.refresh_token);
}
export async function signOut() {
  await SecureStore.deleteItemAsync('access');
  await SecureStore.deleteItemAsync('refresh');
  onSignOut();
}
async function send(method: string, path: string, body?: unknown) {
  if (!BASE || (!__DEV__ && !BASE.startsWith('https://'))) throw new ApiError(0, 'Set a valid EXPO_PUBLIC_API_URL');
  const token = await SecureStore.getItemAsync('access');
  try {
    return await fetch(BASE + path, { method, body: body ? JSON.stringify(body) : undefined,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  } catch {
    throw new ApiError(0, 'Cannot reach the server');
  }
}
let refreshing: Promise<void> | null = null; // one refresh shared by parallel requests
async function refresh() {
  const res = await send('POST', '/auth/refresh', { refresh_token: await SecureStore.getItemAsync('refresh') });
  if (res.status === 401) await signOut();
  if (!res.ok) throw new ApiError(res.status, 'Could not renew your session');
  await save(await res.json());
}
export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res = await send(method, path, body);
  if (res.status === 401 && !path.startsWith('/auth/')) {
    refreshing ??= refresh().finally(() => { refreshing = null; });
    await refreshing;
    res = await send(method, path, body);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data?.error?.message ?? 'Request failed');
  return data as T;
}
export const authenticate = async (mode: 'login' | 'register', email: string, password: string) =>
  save(await api<Tokens>('POST', `/auth/${mode}`, { email, password }));
