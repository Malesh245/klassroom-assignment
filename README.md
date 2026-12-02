# Smart Server Health Diagnostics API

A lightweight FastAPI service that collects live system metrics (CPU, Memory, and Disk utilization), classifies server health (`HEALTHY`, `WARNING`, or `CRITICAL`), and calls the **Groq API** to generate a short diagnostic summary and actionable recommendation—with graceful fallback handling if the AI call fails or times out.

## Project Structure

```text
.
├── main.py            # FastAPI application and GET /api/health-report endpoint
├── metrics.py         # Real-time psutil metric collection and status classification
├── ai_service.py      # Groq API integration, structured prompt, and fallback logic
├── test_app.py        # Automated tests for metrics, API shape, and fallback paths
├── requirements.txt   # Python dependencies
├── .env.example       # Environment variable template
└── README.md          # Setup and usage instructions
```

## Setup Instructions

### 1. Create a Virtual Environment & Install Dependencies

```bash
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install dependencies:

```bash
pip install -r requirements.txt
```

### 2. Configure the Groq API Key

Copy `.env.example` to `.env` and add your free Groq API key from [console.groq.com/keys](https://console.groq.com/keys):

- **Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```
- **macOS / Linux:**
  ```bash
  cp .env.example .env
  ```

Edit `.env`:

```env
GROQ_API_KEY=gsk_your_actual_key_here
GROQ_MODEL=openai/gpt-oss-120b
```

> **Note:** If `GROQ_API_KEY` is missing or invalid, the API will **not** crash—it returns real system metrics alongside a clean fallback diagnostic message.

### 3. Start the Server

```bash
uvicorn main:app --reload
```

The server starts at `http://127.0.0.1:8000` (interactive Swagger docs available at `http://127.0.0.1:8000/docs`).

### 4. Test the Endpoint

Using `curl`:

```bash
curl http://127.0.0.1:8000/api/health-report
```

Or open `http://127.0.0.1:8000/api/health-report` directly in your browser.

### Sample JSON Output

```json
{
  "timestamp": "2026-12-02T16:50:00Z",
  "status": "WARNING",
  "metrics": {
    "cpu_percent": 76.5,
    "memory_percent": 68.2,
    "disk_percent": 54.0
  },
  "ai_analysis": {
    "summary": "Your CPU utilization is elevated at 76.5%, while memory and disk remain within normal limits.",
    "recommendation": "Check for background processes or heavy applications consuming high CPU cycles."
  }
}
```
