# Cover Letter AI

An AI agent that compares your resume to a job listing and generates a personalized **cover letter** as **Word (.docx)** and **PDF** documents.

Accessible via **web**, **email**, and **SMS** — ready to deploy publicly.

## Features

- Upload resumes as **PDF** or **Word (.docx)**
- Provide a job listing via **URL** (LinkedIn, Indeed, Greenhouse, Lever, etc.) or **paste the description**
- AI compares your experience to the role and writes a tailored cover letter
- Download as professional **Word** and **PDF** letter format
- Optional email/SMS notifications with download links
- Inbound **email webhook** (SendGrid Inbound Parse)
- Inbound **SMS webhook** (Twilio)

## Quick Start (Local)

### 1. Install dependencies

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
copy .env.example .env   # Windows
# cp .env.example .env  # macOS/Linux
```

Edit `.env` and set at minimum:

```
ANTHROPIC_API_KEY=sk-ant-your-key-here
APP_URL=http://localhost:8000
```

Or use OpenAI instead:

```
OPENAI_API_KEY=sk-your-key-here
APP_URL=http://localhost:8000
```

### 3. Run the server

```bash
python run.py
```

Open **http://localhost:8000** in your browser.

## API

### `POST /api/cover-letter`

Multipart form fields:

| Field | Required | Description |
|-------|----------|-------------|
| `resume` | Yes | PDF or .docx file |
| `job_url` | One of URL/text | Job listing URL |
| `job_text` | One of URL/text | Pasted job description |
| `notify_email` | No | Email for results |
| `notify_phone` | No | Phone for SMS results |

### `GET /api/download/{filename}`

Download generated Word or PDF files.

### `GET /api/health`

Health check endpoint.

## Email Access (SendGrid Inbound Parse)

1. Deploy the app and note your public URL (e.g. `https://cover-letter-ai.onrender.com`)
2. In SendGrid → Settings → Inbound Parse, add a subdomain (e.g. `coverletter@yourdomain.com`)
3. Set the webhook URL to: `https://your-app-url/webhooks/email`
4. Optionally set `SENDGRID_INBOUND_SECRET` in `.env` and pass it as header `X-Inbound-Secret`

**How to use:** Email your agent address with:
- Job listing URL in subject or body
- Resume attached as PDF or Word

You'll receive a reply with your cover letter download links.

## SMS Access (Twilio)

1. Buy a Twilio phone number
2. Set environment variables:
   ```
   TWILIO_ACCOUNT_SID=...
   TWILIO_AUTH_TOKEN=...
   TWILIO_PHONE_NUMBER=+1...
   ```
3. Configure the phone number's messaging webhook to: `https://your-app-url/webhooks/sms`

**How to use:**
1. Text the job listing URL to your Twilio number
2. Reply with your resume as an MMS attachment (PDF/Word)
3. Receive download links via SMS

## Deploy Live

### Render (recommended)

1. Push this repo to GitHub
2. Go to [render.com](https://render.com) → New → Blueprint
3. Connect the repo (uses `render.yaml`)
4. Set `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`) and `APP_URL` (your Render URL) in the dashboard
5. Deploy

### Railway

1. Push to GitHub
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub
3. Set environment variables from `.env.example`
4. Set `APP_URL` to your Railway public URL

### Docker

```bash
docker build -t cover-letter-ai .
docker run -p 8000:8000 --env-file .env cover-letter-ai
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | One of AI keys | Anthropic API key (recommended) |
| `OPENAI_API_KEY` | One of AI keys | OpenAI API key (alternative) |
| `APP_URL` | Yes (prod) | Public URL for download links |
| `TWILIO_*` | No | Enable SMS access |
| `SMTP_*` | No | Enable outbound email replies |
| `SENDGRID_INBOUND_SECRET` | No | Secure inbound email webhook |

## Project Structure

```
app/
  main.py              # FastAPI application
  config.py            # Settings
  routes/
    api.py             # Web API
    email_webhook.py   # Inbound email
    sms_webhook.py     # Inbound SMS
  services/
    document_parser.py # PDF/Word reading
    job_scraper.py     # Job URL scraping
    ai_analyzer.py     # AI cover letter generation
    document_generator.py # Word/PDF output
    processor.py       # Pipeline orchestration
  static/              # Web UI
```

## License

MIT
