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

- Done (backend/): config, database, models and initial Alembic migration (app/core, app/models, migrations); register, login, refresh, scrypt hashing (app/api/auth.py); timer start, stop, current, sessions by date, weekly totals (app/api/time.py); priorities, mark done, nightly score, streak (app/api/plans.py); LLM interface with stub (app/services/llm.py); validation, login and register rate limit, logging, consistent errors; 6 tests passing (tests/test_app.py).
- Done (mobile/): theme and shared components (src/theme.ts, src/components.tsx); API client with secure token storage and auto refresh (src/api.ts); Login/Register, Home, Timer, Plan screens (src/screens); bottom bar, loading, empty and error states (App.tsx). Type check only.
- Done (voice tutor backend): app/api/tutor.py, app/services/{llm,speech,tutor}.py, conversation/turn/mistake tables, tests/test_tutor.py with mocked providers; 9 tests pass. Built before Phase 1 is finished, at the owner's request.
- Tutor not verified: no real Groq, NIM or Kokoro call has been made. NIM_MODEL is unset.
- Tutor not started: mobile screen, recording, voice activity detection.
- Partly done: not yet run on a phone or emulator. PostgreSQL is configured but only SQLite has been run.
- Not started: logout and token revocation, notifications, APK build configuration.
- Known limits: refresh tokens cannot be revoked (no logout); rate limit is in memory, so one server process only.
- Choices made: streak counts days with at least one priority done; a score left empty is computed from priorities; weeks run Monday to Sunday in Asia/Kolkata; re-saving priorities clears that day's score.
- Open questions: which free NVIDIA NIM model gives the best grammar correction, and whether Kokoro runs fast enough on the chosen EC2 size.

## 9. Next Steps

Tutor first:
- Set GROQ_API_KEY and try a real audio turn. Choose NIM_MODEL.
- Install requirements-tts.txt, set TTS_PROVIDER=kokoro, check speed.
- Build the mobile Voice Tutor screen (push to talk, transcript edit, feedback cards, playback, voice activity detection, error messages).

Then:
1. Run the app on the phone with Expo Go and fix what breaks.
2. Add refresh token revocation and a logout endpoint with tests; wire signOut in the app to it.
3. Add local notifications: morning plan, hourly while a timer runs, night review.
4. Add APK build configuration (eas.json) and build.
5. Run the migration and tests against PostgreSQL.

## 10. Handoff Instructions for Any AI Tool

Read sections 1 to 9 before doing anything. Then do the following.

1. Inspect the repository and compare it with the Status section. Trust the code over the Status section if they disagree, and fix the Status section.
2. Continue from Next Steps in order. Do not skip ahead to later phases.
3. Follow the guardrails in section 6 on every change. Never hard-code keys.
4. After each working session, update sections 8 and 9 so the next tool can pick up cleanly.
5. When asked to write a prompt for another tool, include the project goal, the stack, what is done, what is next, and the guardrails, in that order.
