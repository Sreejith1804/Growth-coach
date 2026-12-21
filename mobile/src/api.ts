import * as SecureStore from 'expo-secure-store';

const BASE = (process.env.EXPO_PUBLIC_API_URL ?? '').replace(/\/$/, '');
const V1 = '/api/v1';

export type Activity = { id: number; name: string; colour: string; archived: boolean };
export type Session = {
  id: number;
  activity_id: number | null;
  activity: string;
  activity_colour: string;
  started_at: string;
  ended_at: string | null;
  day_ist: string;
  duration_seconds: number;
  note: string | null;
  forgotten: boolean;
  focus_rating: 'focused' | 'partly_focused' | 'distracted' | null;
};
export type WeeklyTime = {
  week_start: string;
  total_seconds: number;
  activities: { activity_id: number | null; name: string; colour: string; seconds: number; hours: number }[];
  seconds_by_activity: Record<string, number>;
};
export type PriorityItem = { text: string; done: boolean; activity_id?: number | null };
export type Plan = {
  id: number;
  day: string;
  priorities: PriorityItem[];
  score: number | null;
  note: string | null;
  computation: string | null;
};
export type PlanHistory = {
  streak: number;
  entries: { id: number; day: string; score: number | null; note: string | null; computation: string | null; done_count: number; total_count: number }[];
  weekly_chart: { day: string; score: number | null }[];
};
export type FocusSummary = {
  week_start: string;
  total_checks: number;
  focused_share: number;
  ratings: { focused: number; partly_focused: number; distracted: number };
  by_activity: { activity: string; colour: string; total: number; focused: number; focused_share: number }[];
  by_reason: { reason_group: string; count: number }[];
};
export type TutorTopic = 'casual_chat' | 'interview_practice' | 'daily_life' | 'business_english';
export type TutorConversation = { id: number; topic: TutorTopic; started_at: string; ended_at: string | null; turn_count?: number };
export type TutorCorrection = {
  original_sentence: string;
  corrected_sentence: string;
  reason: string;
  better_phrasing: string;
  error_category: string;
};
export type TutorTurn = {
  id: number;
  role: 'user' | 'tutor';
  transcript: string;
  confidence: number | null;
  created_at: string;
  correction: TutorCorrection | null;
};
export type MistakeItem = { id: number; category: string; count: number; example: string; last_seen_at: string };
export type TutorTurnResponse = {
  needs_confirmation: boolean;
  heard?: string;
  confidence?: number | null;
  said?: string;
  reply?: string;
  feedback?: { original: string; corrected: string; reason: string; better: string; category: string } | null;
  audio_wav_base64?: string | null;
};
export type NewsItem = {
  id: number;
  title: string;
  link: string;
  source: string;
  category: string;
  published_at: string | null;
  summary: string;
  saved: boolean;
  read: boolean;
};
export type NewsSource = { id: number; name: string; feed_url: string; category: string; enabled: boolean };
export type Briefing = { id: number; day: string; generated_text: string; used_fallback: boolean; items: NewsItem[] };
export type WeeklyReview = {
  id: number;
  week_start: string;
  stats: {
    has_enough_data: boolean;
    total_hours_this_week: number;
    total_hours_last_week: number;
    hours_by_activity: { activity: string; this_week_hours: number; last_week_hours: number; delta_hours: number }[];
    average_score: number | null;
    streak: number;
    focused_share: number | null;
    kept_doing: string[];
    kept_skipping: string[];
  };
  generated_text: string;
  suggested_plan: string[];
  accepted_plan: string[] | null;
};
export type LessonQuizResponse = {
  lesson: { id: number; day: string; track: string; topic_slug: string; title: string; body: string };
  quiz: {
    id: number;
    lesson_id: number;
    questions: { question: string; options: string[]; correct_index?: number }[];
    answers: number[] | null;
    score: number | null;
  };
};
export type LearningHistoryItem = { id: number; day: string; track: string; title: string; score: number | null };
export type Expense = { id: number; amount_paise: number; amount_rupees: string; category: string; note: string; day: string };
export type MoneySummary = {
  month: string;
  categories: string[];
  total_paise: number;
  total_rupees: string;
  by_category: {
    category: string;
    spent_paise: number;
    spent_rupees: string;
    budget_paise: number | null;
    budget_rupees: string | null;
    percent_used: number | null;
    status: string;
  }[];
  nudges: { category: string; level: string; percent_used: number; message: string }[];
};
export type SavingsGoal = {
  id: number;
  name: string;
  target_paise: number;
  target_rupees: string;
  saved_paise: number;
  saved_rupees: string;
  progress_percent: number;
  target_date: string | null;
};
export type StrengthsResponse = {
  ready: boolean;
  days_logged: number;
  days_remaining: number;
  snapshot: {
    id: number;
    period_start: string;
    period_end: string;
    ranked_activities: {
      name: string;
      colour: string;
      days_active: number;
      avg_session_minutes: number;
      focused_share: number | null;
      avg_day_score: number | null;
      strength_score: number;
    }[];
    explanation: string;
  } | null;
};
export type ReflectionNote = { id: number; month: string; note: string; created_at: string };

type Tokens = { access_token: string; refresh_token: string };

export class ApiError extends Error {
  constructor(public status: number, message: string, public code: string = 'api_error') {
    super(message);
  }
}

let onSignOut = () => {};
export const setOnSignOut = (fn: () => void) => {
  onSignOut = fn;
};
export const hasSession = async () => !!(await SecureStore.getItemAsync('refresh'));

async function save(t: Tokens) {
  await SecureStore.setItemAsync('access', t.access_token);
  await SecureStore.setItemAsync('refresh', t.refresh_token);
}

export async function signOut() {
  const ref = await SecureStore.getItemAsync('refresh');
  const access = await SecureStore.getItemAsync('access');
  if (ref && access && BASE) {
    try {
      await fetch(`${BASE}${V1}/auth/logout`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
        body: JSON.stringify({ refresh_token: ref }),
      });
    } catch {
      // Best-effort revocation; local tokens are still cleared.
    }
  }
  await SecureStore.deleteItemAsync('access');
  await SecureStore.deleteItemAsync('refresh');
  onSignOut();
}

async function send(method: string, path: string, body?: unknown, isForm = false) {
  if (!BASE || (!__DEV__ && !BASE.startsWith('https://'))) {
    throw new ApiError(0, 'Set a valid EXPO_PUBLIC_API_URL', 'invalid_url');
  }
  const token = await SecureStore.getItemAsync('access');
  const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
  if (!isForm) headers['Content-Type'] = 'application/json';
  try {
    return await fetch(`${BASE}${V1}${path}`, {
      method,
      body: isForm ? (body as FormData) : body !== undefined ? JSON.stringify(body) : undefined,
      headers,
    });
  } catch {
    throw new ApiError(0, 'Cannot reach the server', 'network_error');
  }
}

let refreshing: Promise<void> | null = null;
async function refresh() {
  const res = await send('POST', '/auth/refresh', { refresh_token: await SecureStore.getItemAsync('refresh') });
  if (res.status === 401) await signOut();
  if (!res.ok) throw new ApiError(res.status, 'Could not renew your session', 'refresh_failed');
  await save(await res.json());
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res = await send(method, path, body, false);
  if (res.status === 401 && !path.startsWith('/auth/')) {
    refreshing ??= refresh().finally(() => {
      refreshing = null;
    });
    await refreshing;
    res = await send(method, path, body, false);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data?.error?.message ?? 'Request failed', data?.error?.code ?? 'api_error');
  return data as T;
}

export async function apiUpload<T>(path: string, form: FormData): Promise<T> {
  let res = await send('POST', path, form, true);
  if (res.status === 401) {
    refreshing ??= refresh().finally(() => {
      refreshing = null;
    });
    await refreshing;
    res = await send('POST', path, form, true);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data?.error?.message ?? 'Upload failed', data?.error?.code ?? 'api_error');
  return data as T;
}

export const authenticate = async (mode: 'login' | 'register', email: string, password: string) =>
  save(await api<Tokens>('POST', `/auth/${mode}`, { email, password }));
