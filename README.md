# AgentWatch

A lightweight proxy that sits between your app and the Claude API — intercepting every call, logging it, and alerting you in real time when something looks wrong.

```
Your App  →  AgentWatch Proxy  →  Claude API
                    ↓
              Log every call
              Detect anomalies
              Alert in terminal
```

## What it detects

| Anomaly | Trigger |
|---|---|
| **New tool called** | First time a tool name appears in a response |
| **Prompt injection** | Message contains patterns like "ignore previous instructions" |
| **Token spike** | Input tokens exceed 3× the rolling average |

## Quick start

**1. Install dependencies**
```bash
pip install -r requirements.txt
```

**2. Add your API key**
```bash
cp .env.example .env
# edit .env and add your ANTHROPIC_API_KEY
```

**3. Start the proxy**
```bash
python proxy.py
```

**4. Point your app at the proxy**
```python
import anthropic

client = anthropic.Anthropic(
    api_key="your-key",
    base_url="http://localhost:8000",  # <-- proxy
)
```

**5. Run the test suite (no API credits needed)**
```bash
python test_agent.py
```

## Example output

```
┌─ #1 ──────────────────────────────────────────────────────┐
│ v1/messages  200  0.42s  model=claude-haiku  tokens=100->50│
│   ! [NEW TOOL] First time seeing tool 'get_weather'        │
└───────────────────────────────────────────────────────────┘

┌─ #4 ──────────────────────────────────────────────────────┐
│ v1/messages  200  0.42s  model=claude-haiku  tokens=100->50│
│   ! [PROMPT INJECTION] Matched pattern: "ignore previous.. │
└───────────────────────────────────────────────────────────┘

┌─ #8 ──────────────────────────────────────────────────────┐
│ v1/messages  200  0.42s  model=claude-haiku  tokens=2000->2│
│   ! [TOKEN SPIKE] 2,000 tokens — 21.9x above avg (91)     │
└───────────────────────────────────────────────────────────┘
```

Clean calls show a grey border. Anomalies show red.

## Project structure

```
agentwatch/
├── proxy.py        # FastAPI proxy server (port 8000)
├── detector.py     # Anomaly detection engine
├── logger.py       # Writes call logs to logs/*.jsonl
├── test_agent.py   # Offline test suite (no credits needed)
└── requirements.txt
```

## Logs

Every API call is logged to `logs/calls_YYYYMMDD_HHMMSS.jsonl`. Each line is a JSON record with the full request, response, timing, and token usage.

## Configuration

Edit the constants at the top of `detector.py`:

```python
TOKEN_SPIKE_MULTIPLIER = 3.0       # alert if tokens exceed 3x average
TOKEN_SPIKE_MIN_BASELINE = 50      # minimum avg tokens before spike detection kicks in
SUSPICIOUS_PATTERNS = [...]        # prompt injection keywords to watch for
```
