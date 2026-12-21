#!/usr/bin/env bash
set -euo pipefail

# Run on Ubuntu 24.04 EC2 instance AFTER configuring an AWS Billing Alert.
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip postgresql postgresql-contrib caddy

sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='coach'" | grep -q 1 || \
  sudo -u postgres psql -c "CREATE USER coach WITH PASSWORD 'CHANGE_ME_STRONG_PASSWORD';"
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='coach'" | grep -q 1 || \
  sudo -u postgres psql -c "CREATE DATABASE coach OWNER coach;"

cd /opt/growth-coach/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

echo "1) Edit /opt/growth-coach/backend/.env with DATABASE_URL=postgresql+psycopg://coach:PASSWORD@localhost/coach and API keys."
echo "2) Run: alembic upgrade head"
echo "3) Copy deploy/growth-coach.service to /etc/systemd/system/ and run: sudo systemctl enable --now growth-coach"
echo "4) Edit /etc/caddy/Caddyfile from deploy/Caddyfile and run: sudo systemctl reload caddy"
echo "5) Install daily backup & morning news cron:"
echo "   (crontab -l 2>/dev/null; echo '0 2 * * * /opt/growth-coach/deploy/backup_postgres.sh'; echo '0 1 * * * cd /opt/growth-coach/backend && .venv/bin/python -m app.jobs.fetch_news >> /var/log/coach-news.log 2>&1') | crontab -"
