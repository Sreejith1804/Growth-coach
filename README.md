# Growth Coach

A personal Android app that acts as a daily growth coach: time tracking, daily priorities, scores and streaks. FastAPI backend, React Native (Expo) app. See SPEC.md for the plan and status.

## Backend and tests (from the repository root)

    cd backend
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env    # set JWT_SECRET to 32+ random characters
    alembic upgrade head
    python -m pytest
    uvicorn app.main:app --host 0.0.0.0 --port 8000

## Mobile app (second terminal, from the repository root)

    cd mobile
    npm install
    cp .env.example .env    # set your computer's IP address
    npx expo start
