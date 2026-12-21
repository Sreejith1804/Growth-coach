# Personal Growth Coach - Master Spec

This document is the single source of truth for the project. Any AI tool or person who reads it should be able to understand what we are building, what is already done, and what to do next. Always read the Status and Handoff sections first.

## 1. Owner and Goal

Owner: Sreejith, 2026 BTech graduate in AI and Data Science from Tamil Nadu, India. Targeting GenAI application developer and AI-integrated backend roles.

Goal: a personal, installable Android app that acts as a daily growth coach for one user. It must keep the owner active, stop procrastination, track how time is spent, build knowledge across many fields, and improve spoken English. It must feel like a professional product, not a college project. It is also a portfolio piece.

The owner has no paid subscriptions and no credit card that works for most cloud signups, so every component must run on free tiers, open-source models, or existing AWS credits.

## 2. Core Modules

1. Work and time tracker. Clock in and clock out with an activity label such as reading, editing practice, English practice, or coding. Logs hours per activity, like an office attendance system. Weekly report of where time really went.
2. Daily plan and score. Each morning the user picks three priorities. During the day the app asks what the user is doing. Each night it scores the day. Streaks and weekly trends are shown.
3. Distraction check. When a focus block ends, the app asks what really happened and logs the honest answer.
4. Weekly review. Every Sunday the agent summarises what the user kept doing and what they kept skipping, and adjusts next week’s plan.
5. News briefing. A daily short briefing on India and world current affairs from free RSS feeds, summarised by the language model.
6. Learning rotation. One small topic a day, rotating through business, personal finance, tech trends and a new skill. About ten minutes, then a short quiz.
7. Money tracker. The user logs expenses, sees where the salary leaks, and gets saving nudges. Also teaches finance by doing.
8. English speaking tutor. Real-time voice conversation like a friend or teacher. It corrects grammar, word choice and sentence flow. It does not correct accent. The user is from Tamil Nadu and the goal is clear communication, not a fake accent.
9. Strengths discovery. After about a month of logs, the agent analyses which activities the user sticks with, loses track of time in, and scores well on, to help the user find what they are good at. Long term the user wants to become an entrepreneur.

## 3. Build Priority

Phase 1: authentication, work and time tracker, daily plan and score, local notifications. Phase 2: weekly review, distraction check, news briefing. Phase 3: English speaking tutor. Phase 4: learning rotation, money tracker, strengths discovery.

Do not start a later phase until the earlier one works end to end on a real phone.

## 4. Tech Stack (all free)

| Layer | Choice | Why |
| --- | --- | --- |
| Mobile app | React Native, built as a standalone Android APK | Installs like a normal app and works without the laptop or shared Wi-Fi |
| Backend | FastAPI (Python) | Owner’s existing skill base |
| Database | PostgreSQL with Alembic migrations | Proper schema versioning |
| Language model | NVIDIA NIM free API as primary, Groq as fallback | Free tiers, OpenAI-compatible endpoints |
| Speech to text | Groq Whisper large v3 turbo | Free tier, handles Indian English well |
| Text to speech | Kokoro, self-hosted on the backend | Open source, no limits, runs on CPU |
| News | Free RSS feeds from The Hindu, BBC and similar | No key needed |
| Hosting | AWS EC2 small instance on existing credits, with a billing alert | Always on, no sleeping |
| Reminders | Local notifications scheduled on the phone | Fire on time even if the server is down |

The phone never runs models. It records audio, shows screens and schedules reminders. All intelligence lives on the backend.

## 5. Architecture Rules

1. The app talks only to the backend over HTTPS with token authentication.
2. The backend wraps every model call behind one provider interface, so switching from NVIDIA NIM to Groq or another provider is a config change.
3. Voice flow: phone records audio, backend transcribes it, the language model replies and corrects, Kokoro speaks, audio returns to the phone.
4. Every daily plan, time log, score and note is stored in the database so the weekly review and strengths analysis have real data.
5. Reminders never depend on the server. The server only sends schedule suggestions that the app stores locally.

## 6. Guardrails

- Password hashing and short-lived access tokens with refresh tokens.
- Input validation on every endpoint with Pydantic models.
- Rate limits on login and on any endpoint that calls a language model.
- API keys only in environment variables, never in the repository.
- Structured logging and clear error responses, with no stack traces sent to the app.
- Automated tests for the time tracker, scoring logic and authentication.
- English tutor prompt must ignore accent and correct only grammar, word choice and sentence flow.
- Language model replies for scoring and review must be grounded in the user’s logged data, not invented.
- A billing alert on AWS before any deployment.

## 7. UI Direction

The app should look like a professional business product. Use a consistent dark or neutral theme, one accent colour, a fixed type scale, and a reusable component set: cards, buttons, inputs, list rows, charts and bottom navigation. Home screen shows today’s three priorities, the running work timer, and the current streak. No clutter, no default-looking screens. Use a UI component library or design skill so every screen shares the same look.

## 8. Status

Update this section at the end of every working session.

- Done (shared conventions & auth): `/api/v1` router prefix (`app/main.py`), `{ "error": { "code", "message" } }` error format, UTC `created_at`/`updated_at` timestamps across all models, `Asia/Kolkata` date helpers (`app/core/time_utils.py`), refresh token persistence, rotation, and `POST /api/v1/auth/logout` revocation (`app/api/auth.py`).
- Done (backend Modules 1–9):
  - Module 1 (`app/api/time.py`): `Activity` defaults + custom activities, one-at-a-time auto-stop with notice, 12-hour forgotten-session auto-close & flag, session edit/delete/date-range list, IST-clipped weekly totals.
  - Module 2 (`app/api/plans.py`, `app/services/scoring.py`): optional linked `activity_id` per priority, documented 70/30 priority+time formula, manual override requiring a note, re-save `score_exists_warning` protection, plan history & streak.
  - Module 3 (`app/api/focus.py`): skippable focus checks, keyword reason grouping, weekly summary by activity and reason.
  - Module 4 (`app/api/tutor.py`, `app/services/{llm,speech,tutor}.py`): topic selection, conversation history & end endpoint, audio/text/confirm turns, opt-in audio storage, mistake tracking with `last_seen_at`, accent-safe prompt, mocked tests.
  - Module 5 (`app/api/news.py`, `app/services/news.py`): RSS feed fetcher + duplicate merging, India/World ~5-item briefing cache, grounded LLM summary, read-aloud TTS endpoint, save/read flags, yesterday fallback on feed failure.
  - Module 6 (`app/api/weekly.py`, `app/services/weekly.py`): backend-computed week-over-week stats, insufficient-data guard, grounded LLM narrative, editable next-week plan accept endpoint.
  - Module 7 (`app/api/learning.py`, `app/services/learning.py`): fixed track rotation across 4 tracks, 31 topics/track guaranteeing 30-day no-repeat rule, daily lesson + 3-5 MCQ quiz & history.
  - Module 8 (`app/api/money.py`): whole-paise expense storage, category budgets with 80% / 100% rule-based nudges, savings goals CRUD.
  - Module 9 (`app/api/strengths.py`, `app/services/strengths.py`): 30-day minimum gate, activity ranking metrics, pattern-in-data explanation, monthly reflections.
- Done (Alembic & tests): migration `c4e9a1b2d3f4_full_modules.py` verified (`upgrade head -> downgrade base -> upgrade head` on SQLite); all backend tests pass with mocked LLM/STT/RSS providers.
- Done (mobile/): complete Expo React Native UI for all 9 modules (`src/screens/{Auth,Home,Timer,Plan,Tutor,News,Weekly,Learning,Money,Strengths,More}.tsx`), `/api/v1` client with token refresh + logout (`src/api.ts`), `expo-audio` push-to-talk recording + WAV playback (`src/audioHelper.ts`), `expo-notifications` daily/Sunday reminders (`src/notifications.ts`), `eas.json` APK config, and `app.json` Android permissions. Typecheck (`npx tsc --noEmit`) passes.
- Done (deploy/): systemd unit (`deploy/growth-coach.service`), Caddy HTTPS proxy (`deploy/Caddyfile`), daily `pg_dump` backup script (`deploy/backup_postgres.sh`), EC2 setup script (`deploy/ec2_setup.sh`), and updated `README.md`.
- Not verified live (requires external keys / cloud / phone): real Groq Whisper + NVIDIA NIM + Kokoro CPU speed test; PostgreSQL migration/test run on live Postgres; AWS billing alert + EC2 deployment; EAS Android APK build & end-to-end verification on a physical phone.

## 9. Next Steps

1. Set `GROQ_API_KEY`, `NVIDIA_API_KEY`, and `NIM_MODEL` in `backend/.env` and verify one live voice tutor turn + Kokoro CPU TTS (`pip install -r requirements-tts.txt`, `TTS_PROVIDER=kokoro`).
2. Create an AWS Billing Alert, provision an EC2 instance, run `deploy/ec2_setup.sh` with PostgreSQL, run `alembic upgrade head`, and verify `/health` over HTTPS.
3. Build the standalone Android APK with `mobile/eas.json` pointing `EXPO_PUBLIC_API_URL` to the production HTTPS backend.
4. Run every module's done-when check on a real Android phone.

## 10. Handoff Instructions for Any AI Tool

Read sections 1 to 9 before doing anything. Then do the following.

1. Inspect the repository and compare it with the Status section. Trust the code over the Status section if they disagree, and fix the Status section.
2. Continue from Next Steps in order. Do not skip ahead to later phases.
3. Follow the guardrails in section 6 on every change. Never hard-code keys.
4. After each working session, update sections 8 and 9 so the next tool can pick up cleanly.
5. When asked to write a prompt for another tool, include the project goal, the stack, what is done, what is next, and the guardrails, in that order.
