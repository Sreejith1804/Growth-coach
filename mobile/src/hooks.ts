import { useCallback, useEffect, useState } from 'react';
import { api, ApiError, Plan } from './api';

export const today = () => new Date().toLocaleDateString('en-CA'); // YYYY-MM-DD, phone time
export const clock = (s: number) =>
  [s / 3600, (s / 60) % 60, s % 60].map(n => String(Math.floor(n)).padStart(2, '0')).join(':');
export const getPlan = () => api<Plan>('GET', `/plans/${today()}`).catch(e => {
  if (e instanceof ApiError && e.status === 404) return null;
  throw e;
});
export function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const run = useCallback(async (action?: () => Promise<unknown>) => {
    setLoading(true); setError('');
    try { await action?.(); setData(await load()); }
    catch (e) { setError((e as Error).message); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { run(); }, [run]);
  return { data, error, loading, run, retry: () => { run(); } };
}
export function useElapsed(start?: string) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  return start ? clock(Math.max(0, (now - Date.parse(start)) / 1000)) : '00:00:00';
}
