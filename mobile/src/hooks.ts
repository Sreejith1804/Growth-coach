import { useCallback, useEffect, useState } from 'react';
import { api, ApiError, Plan } from './api';

export const today = () =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date());

export const currentMonth = () => today().slice(0, 7);

export const formatIstTime = (iso: string) =>
  new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' }).format(
    new Date(iso),
  );

export const formatIst24h = (iso: string) =>
  new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: false }).format(
    new Date(iso),
  );

/** Converts IST YYYY-MM-DD + HH:MM into an ISO UTC timestamp string, or null if invalid. */
export function istTimeToUtcIso(dayIst: string, hhmm: string): string | null {
  const m = /^(\d{2}):(\d{2})$/.exec(hhmm.trim());
  if (!m) return null;
  const h = Number(m[1]);
  const min = Number(m[2]);
  if (h > 23 || min > 59) return null;
  const dt = new Date(`${dayIst}T${m[1]}:${m[2]}:00+05:30`);
  return Number.isNaN(dt.getTime()) ? null : dt.toISOString();
}

export const formatIstDate = (iso: string) =>
  new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' }).format(
    new Date(iso),
  );

export const clock = (s: number) =>
  [s / 3600, (s / 60) % 60, s % 60].map(n => String(Math.floor(n)).padStart(2, '0')).join(':');

/** Converts rupee string like "125.50" to integer paise without floating-point rounding bugs. */
export function paiseFromRupeesInput(raw: string): number {
  const clean = raw.trim();
  if (!/^\d+(\.\d{1,2})?$/.test(clean)) return 0;
  const [rs, ps = ''] = clean.split('.');
  return Number(rs) * 100 + Number(ps.padEnd(2, '0'));
}

export const getPlan = (day = today()) =>
  api<Plan>('GET', `/plans/${day}`).catch(e => {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  });

export function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const run = useCallback(
    async (action?: () => Promise<unknown>) => {
      setLoading(true);
      setError('');
      try {
        await action?.();
        setData(await load());
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoading(false);
      }
    },
    [load],
  );
  useEffect(() => {
    run();
  }, [run]);
  return { data, error, loading, run, retry: () => { run(); } };
}

export function useElapsed(start?: string) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  return start ? clock(Math.max(0, (now - Date.parse(start)) / 1000)) : '00:00:00';
}
