# CodeMaster – Full Stack (Flask + MongoDB)

A coding education platform with a Python Flask REST API and MongoDB database, serving the original multi-page frontend.

---

## Project Structure

```
codemaster/
├── backend/
│   ├── app.py               ← Flask application + all API routes
│   ├── requirements.txt     ← Python dependencies
│   └── .env                 ← Environment variables (edit before running)
│
└── frontend/
    └── static/              ← All HTML, CSS, JS files (served by Flask)
        ├── index.html
        ├── login.html
        ├── register.html
        ├── dashboard.html
        ├── profile.html
        ├── selftest.html
        ├── learn.html
        ├── practice.html
        ├── contest.html
        ├── leaderboard.html
        ├── offline.html
        ├── shared.css
        └── nav.js           ← Shared API client + nav renderer
```

---

## Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | 3.10+ | https://python.org |
| MongoDB | 6.0+ | https://mongodb.com/try/download/community |
| pip | latest | comes with Python |

---

## Quick Start

### 1. Start MongoDB

**Windows:**
```
net start MongoDB
```
**macOS (Homebrew):**
```bash
brew services start mongodb-community
```
**Linux:**
```bash
sudo systemctl start mongod
```

---

### 2. Set Up Python Environment

```bash
cd backend

# Create virtual environment (recommended)
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### 3. Configure Environment

Edit `backend/.env`:
```env
MONGO_URI=mongodb://localhost:27017
JWT_SECRET=your-long-random-secret-here
JWT_EXPIRES_HOURS=72
PORT=5000
FLASK_ENV=development
```

> ⚠️ Change `JWT_SECRET` to a long random string before deploying.

---

### 4. Run the Server

```bash
cd backend
python app.py
```

You should see:
```
  CodeMaster API  →  http://localhost:5000
  Frontend        →  http://localhost:5000/index.html
  MongoDB         →  mongodb://localhost:27017
```

Open **http://localhost:5000** in your browser.

---

## API Reference

All endpoints return `{ "success": true, "data": {...} }` on success  
or `{ "success": false, "error": "message" }` on failure.

Protected routes require `Authorization: Bearer <token>` header.

### Auth

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/register` | `{name, email, password, goal?}` | Register new user |
| POST | `/api/auth/login` | `{email, password}` | Login, returns JWT |
| GET  | `/api/auth/me` | — | Get current user profile |

### Profile

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| PUT | `/api/profile` | `{name?, goal?}` | Update profile |

### Self Test

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| POST | `/api/selftest/submit` | `{score_pct, correct, total, level, strengths, weaknesses}` | Save result + set level |
| GET  | `/api/selftest/history` | — | Last 10 test results |

### Practice

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| POST | `/api/practice/submit` | `{problem_id, problem_name, difficulty, topic, language, code, passed}` | Submit solution (+10 pts) |
| GET  | `/api/practice/submissions` | — | All submissions |

### Downloads (Offline)

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| GET    | `/api/downloads` | — | List saved materials |
| POST   | `/api/downloads` | `{name, course, level}` | Save a material |
| DELETE | `/api/downloads/<name>` | — | Remove a material |

### Leaderboard

| Method | Endpoint | Params | Description |
|--------|----------|--------|-------------|
| GET | `/api/leaderboard` | `?period=day\|week\|month` | Top 20 coders |

### Contest

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| POST | `/api/contest/join` | `{contest_name}` | Join a contest (+5 pts) |
| GET  | `/api/contest/my`  | — | My contest registrations |

### Stats & Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/stats` | Aggregated dashboard stats |
| GET | `/api/health` | Server + MongoDB status check |

---

## MongoDB Collections

| Collection | Contents |
|------------|----------|
| `users` | User accounts (hashed passwords, level, score, streak) |
| `submissions` | Practice problem submissions |
| `selftest_results` | Self-test history |
| `downloads` | Offline saved materials |
| `leaderboard` | Score/rank entries (one per user) |
| `contest_participants` | Contest registrations |

---

## How the Frontend Connects

The frontend files in `static/` use `nav.js` which exports a global `CM` object.  
Every page calls `CM.*` methods that make `fetch()` calls to `http://localhost:5000/api/*`.

**JWT token flow:**
1. User logs in → server returns JWT token
2. Token stored in `localStorage` (`cm_token`)
3. Every subsequent API call includes `Authorization: Bearer <token>`
4. User object cached in `localStorage` (`cm_user`) for instant UI render

---

## Deployment Notes

For production:
- Set `FLASK_ENV=production` in `.env`
- Use a WSGI server: `pip install gunicorn && gunicorn -w 4 app:app`
- Use MongoDB Atlas for cloud database: update `MONGO_URI` accordingly
- Update `const API = 'http://localhost:5000'` in `nav.js` to your production URL
- Enable HTTPS (use Nginx as reverse proxy)
