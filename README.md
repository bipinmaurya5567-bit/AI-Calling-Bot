# 🤖 AI Achievement Calling Bot

> A production-ready AI-powered calling bot that automatically calls users, asks about their achievements, and stores insights — built with **Groq AI**, **Twilio**, and **FastAPI**.

[![Python](https://img.shields.io/badge/Python-3.11+-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.136-green)](https://fastapi.tiangolo.com)
[![Groq](https://img.shields.io/badge/Groq-llama--3.3--70b-orange)](https://groq.com)
[![Twilio](https://img.shields.io/badge/Twilio-Voice-red)](https://twilio.com)

---

## ✨ Features

| Stage | Feature |
|-------|---------|
| 1 | Terminal chatbot with Groq AI |
| 2 | Voice assistant on PC (mic + speaker) |
| 3 | Inbound phone calls via Twilio |
| 4 | Outbound auto-dialing + contact scheduler |
| 5 | Intent detection, achievement extraction, Hindi/English support |
| 6 | Production API + web dashboard + Railway deploy |

---

## 🏗️ Project Structure

```
calling-bot/
├── backend/
│   ├── main.py            # FastAPI app (CORS, API routes, logging)
│   ├── groq_client.py     # Groq AI with personalized prompts
│   ├── twilio_handler.py  # Inbound/outbound Twilio webhooks
│   ├── outbound.py        # make_call() engine
│   ├── database.py        # SQLite (callers, achievements, calls)
│   ├── intent_detector.py # Intent + language + achievement extraction
│   ├── analytics.py       # Metrics and daily report
│   ├── scheduler.py       # APScheduler auto-dialer
│   └── auth.py            # X-API-Key authentication
├── frontend/
│   ├── index.html         # Dashboard UI
│   ├── dashboard.js       # Dashboard logic
│   └── style.css          # Dark glassmorphic design
├── calls/
│   └── transcripts/       # Per-call JSON transcripts
├── logs/
│   └── app.log            # Application logs
├── contacts.csv           # Scheduled call contacts
├── .env                   # Environment variables
├── requirements.txt
├── Procfile               # Railway/Heroku deploy
└── README.md
```

---

## ⚙️ Environment Variables

Create a `.env` file in the project root:

```env
# Groq AI
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+1xxxxxxxxxx

# Dashboard
DASHBOARD_API_KEY=your-strong-secret-key-here
```

---

## 🚀 Local Setup

### 1. Clone & install
```bash
git clone https://github.com/your-username/ai-calling-bot.git
cd ai-calling-bot/calling-bot
pip install -r requirements.txt
```

### 2. Configure `.env`
Fill in all values from [console.twilio.com](https://console.twilio.com) and [console.groq.com](https://console.groq.com).

### 3. Run the server
```bash
uvicorn backend.main:app --reload --port 8000
```

### 4. Start ngrok (in a separate terminal)
```bash
ngrok http 8000
```
Copy the `https://xxxx.ngrok.io` URL.

### 5. Configure Twilio dashboard
| Field | Value |
|-------|-------|
| A Call Comes In → Webhook | `https://xxxx.ngrok.io/incoming-call` |
| Status Callback URL | `https://xxxx.ngrok.io/call-status` |
| Method (both) | HTTP POST |

### 6. Open dashboard
Visit `http://localhost:8000` and enter your `DASHBOARD_API_KEY`.

---

## 📞 Run Modes

### Terminal Chat (Stage 1)
```bash
python main.py
```

### PC Voice Bot (Stage 2)
```bash
python voice_bot.py
```

### Scheduler — auto-dial contacts (Stage 4)
Edit `contacts.csv`:
```csv
name,phone_number,call_time
Bipin,+91XXXXXXXXXX,14:00
John,+1XXXXXXXXXX,15:30
```
Then run:
```bash
python -m backend.scheduler --base-url https://xxxx.ngrok.io
```

### Analytics Report
```bash
python -m backend.analytics
```

---

## 🌐 API Endpoints

All `/api/*` endpoints require the `X-API-Key` header.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Dashboard UI |
| GET | `/health` | Health check (no auth) |
| GET | `/api/calls` | List all calls |
| GET | `/api/calls/{id}/transcript` | Get full transcript |
| GET | `/api/analytics` | Stats + top keywords |
| GET | `/api/make-call?number=+91XXX&name=Bipin` | Trigger outbound call |
| GET | `/api/achievements` | All extracted achievements |
| POST | `/incoming-call` | Twilio inbound webhook |
| POST | `/outbound-call` | Twilio outbound webhook |
| POST | `/handle-speech` | Twilio speech webhook |
| POST | `/call-status` | Twilio status webhook |

---

## 🚂 Deploy to Railway

1. Push code to GitHub
2. Go to [railway.app](https://railway.app) → **New Project → Deploy from GitHub**
3. Select your repo
4. Add environment variables (same as `.env`)
5. Railway auto-detects the `Procfile`:
   ```
   web: uvicorn backend.main:app --host 0.0.0.0 --port $PORT
   ```
6. Copy the Railway public URL → set as Twilio webhook

---

## 🧠 AI System Prompt

```
You are an AI achievement coach making a real phone call.
Your mission: ask users about their achievements, proud moments,
struggles they overcame, lessons learned, and future goals.
Be warm, encouraging, and curious. Celebrate their wins.
Ask one thoughtful question at a time.
Keep every response under 2 sentences.
End the call by saying their achievements are inspiring
and wishing them success.
```

**Model:** `llama-3.3-70b-versatile` via Groq API  
**Languages:** English 🇬🇧 + Hindi 🇮🇳 (auto-detected)

---

## 🗄️ Database Schema

```sql
callers      (id, name, phone, first_call_date, total_calls)
achievements (id, caller_id, achievement_text, detected_at)
calls        (id, caller_id, call_sid, duration, transcript, date)
```

---

## 📊 Intent Detection Categories

| Intent | Description |
|--------|-------------|
| `sharing_achievement` | Caller describes an accomplishment |
| `asking_help` | Caller needs advice or guidance |
| `expressing_doubt` | Caller doubts themselves |
| `off_topic` | Unrelated to achievements |
| `ending_call` | Caller wants to stop |

---

## 👨‍💻 Author

**Bipin Maurya** — AI/ML Portfolio Project  
Built with ❤️ using Groq AI + Twilio + FastAPI

---

## 📄 License

MIT License — free to use, modify, and distribute.
