# Personal Growth Coach

A personal Android app that acts as a daily growth coach across 9 modules:

1. **Work & Time Tracker** — activity picker, one-at-a-time timer (auto-stops previous), 12h forgotten-session rule, day-grouped logs, weekly bar chart.
2. **Daily Plan & Score** — 3 morning priorities (with optional linked activities), nightly formula/override score, streak, weekly score chart.
3. **Distraction Check** — skippable post-timer focus check (`focused`, `partly_focused`, `distracted`) and weekly focus summary by activity & reason.
4. **English Speaking Tutor** — push-to-talk voice conversation (Groq Whisper STT -> NVIDIA NIM / Groq LLM -> Kokoro CPU TTS), transcript confirmation, mistake memory, accent-safe corrections.
5. **News Briefing** — India & World RSS briefing (The Hindu, BBC), story deduplication, grounded LLM summary, read-aloud, saved items, yesterday fallback.
6. **Weekly Review** — Sunday review computed strictly from logged metrics vs. last week, editable next-week plan.
7. **Learning Rotation** — daily 10-minute lesson across 4 rotating tracks (`business`, `personal_finance`, `tech_trends`, `new_skill`) with 30-day no-repeat rule and MCQ quiz.
8. **Money Tracker** — expenses stored in whole paise, category budgets with 80% rule nudges, savings goals.
9. **Strengths Discovery** — 30-day minimum gate, activity ranking metrics, pattern-labeled summary, monthly reflection notes.

All backend routes sit under `/api/v1` with Bearer JWT auth, refresh token rotation & revocation, UTC `created_at`/`updated_at` timestamps, `Asia/Kolkata` display dates, Pydantic validation, and `{ "error": { "code", "message" } }` responses.

---

## 1. Local Backend Setup & Tests

```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Optional for self-hosted Kokoro TTS:
# pip install -r requirements-tts.txt

cp .env.example .env
# Edit .env: set JWT_SECRET (32+ chars), GROQ_API_KEY, NVIDIA_API_KEY, NIM_MODEL, LLM_PROVIDER=nim,groq

alembic upgrade head
python -m pytest -v
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 2. Mobile App Setup & Typecheck

```bash
cd mobile
npm install
cp .env.example .env
# Edit .env: set EXPO_PUBLIC_API_URL=http://YOUR-LAPTOP-IP:8000

npx tsc --noEmit
npx expo start
```

## 3. Standalone Android APK Build

Set `EXPO_PUBLIC_API_URL=https://your-production-domain` in `mobile/.env` or EAS environment variables, then build with [eas.json](mobile/eas.json):

```bash
cd mobile
npx eas-cli login
npx eas-cli build -p android --profile preview
```

## 4. AWS EC2 Production Deployment

> **Important:** Create an AWS Billing Alert in AWS Billing & Cost Management *before* launching any EC2 instance.

Deployment files live in [deploy/](deploy):
- [deploy/ec2_setup.sh](deploy/ec2_setup.sh) — installs Python venv, PostgreSQL, and Caddy on Ubuntu 24.04 EC2
- [deploy/growth-coach.service](deploy/growth-coach.service) — systemd unit with `Restart=always`
- [deploy/Caddyfile](deploy/Caddyfile) — automatic HTTPS reverse proxy to `127.0.0.1:8000`
- [deploy/backup_postgres.sh](deploy/backup_postgres.sh) — daily compressed `pg_dump` backup with 14-day retention

High-level steps on EC2:
1. Open ports `22`, `80`, `443` in the EC2 Security Group.
2. Clone the repo to `/opt/growth-coach` and run `bash deploy/ec2_setup.sh`.
3. Create `/opt/growth-coach/backend/.env` with `DATABASE_URL=postgresql+psycopg://coach:STRONG_PASSWORD@localhost/coach`, a 32+ char `JWT_SECRET`, and API keys.
4. Run `alembic upgrade head` inside `/opt/growth-coach/backend`.
5. Install `deploy/growth-coach.service` and `deploy/Caddyfile`, then start both services (`systemctl enable --now growth-coach caddy`).
6. Add daily PostgreSQL backups and morning news pre-fetch (06:30 IST = 01:00 UTC) to crontab:
   - `0 2 * * * /opt/growth-coach/deploy/backup_postgres.sh`
   - `0 1 * * * cd /opt/growth-coach/backend && .venv/bin/python -m app.jobs.fetch_news >> /var/log/coach-news.log 2>&1`
