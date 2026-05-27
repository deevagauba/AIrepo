# RepoAI — AI Repository Analyzer

A professional Flask web app with SQLite3 to search, analyze, and save GitHub repositories.

## Features
- 🔍 AI-enhanced GitHub repository search
- 💾 SQLite3 database (users, history, saved repos, activity log, contact messages)
- 🔐 Secure SHA-256 authentication + admin panel
- 📌 Save/bookmark repositories
- 📊 Full search history with delete
- 👤 User profiles with bio & password change
- 🌐 Public pages: Landing, About, Features, Contact
- 📱 Fully responsive

## Quick Start

```bash
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000

**Admin login:** `admin@repoai.com` / `admin123`

## GitHub Token (optional but recommended)
Add your free token to `.env` to get 30 req/min instead of 10:
1. Go to https://github.com/settings/tokens
2. Generate a token (no special scopes needed)
3. Add to `.env`: `GITHUB_TOKEN=your_token_here`

## Database
SQLite3 file located at `database/app.db`. Tables:
- `users` — accounts & roles
- `search_history` — all searches per user
- `saved_repos` — bookmarked repositories
- `activity_log` — audit trail
- `contact_messages` — contact form submissions

Admins can view DB status at Admin Panel → DB Status tab.
