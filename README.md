

# 📌 Agentic AI Chrome Extension

An experimental **Chrome Extension + FastAPI backend** that connects to **Gemini** for agentic AI workflows.

* 🌐 **Summarize any webpage** opened in your browser.
* 🎥 **Summarize YouTube videos** by fetching transcripts.
* 🌍 **Translate text** into multiple languages.
* 📈 **Multi-step Agentic Research (NEW!)**:
  Ask the AI to analyze a stock by fetching **recent news** and linking it with **daily stock price changes**.
  → The LLM plans, calls the tool, gets results, then reflects to provide insights.
  → Shows the full **Agent Transcript** (reasoning + tool outputs).

---

## 🚀 How it works

The workflow combines a **Chrome extension frontend** with a **Python FastAPI backend**:

1. **Chrome Extension** (popup UI + content script):

   * Lets you run summarization, translation, or agentic research on the current tab.
   * Displays results directly in the popup.
   * Persists conversation history so each agent run includes past steps.

2. **FastAPI Server (app.py)**:

   * Connects to **Gemini** (`gemini-2.0-flash`) for reasoning/planning.
   * Exposes endpoints for:

     * `/summarize` → YouTube/video/webpage summarization.
     * `/translate` → Language translation.
     * `/agent` → Multi-step stock research.
   * Implements a **tool** (`news_vs_price`) that fetches:

     * News headlines (via Yahoo Finance).
     * Historical stock data (via yfinance).
     * Links both by date for analysis.

---

## 🛠️ Tech Stack

* **Frontend**: Chrome Extension (Manifest V3) with popup UI
* **Backend**: FastAPI + Python
* **LLM**: Google Gemini API
* **Libraries**:

  * `yfinance`, `pandas` (for stock research)
  * `youtube-transcript-api` (for video transcripts)
  * `python-dotenv`, `requests`, `fastapi`, `uvicorn`

---

## 📂 Project Structure

```
extension/
 ├── manifest.json
 ├── popup.html / popup.js
 ├── background.js
 ├── content.js
 └── options.html

server/
 ├── app.py
 ├── requirements.txt
 └── .env   # contains GEMINI_API_KEY
```

---

## ⚙️ Setup & Run

### 1. Clone repo & install dependencies

```bash
git clone <your-repo>
cd server
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Add API key

Create a `.env` file in `server/`:

```env
GEMINI_API_KEY=your_google_gemini_api_key
```

### 3. Start backend server

```bash
uvicorn app:app --reload --port 8080
```

### 4. Load Chrome Extension

* Open Chrome → Extensions → Manage Extensions → Enable **Developer Mode** → **Load Unpacked** → select `extension/` folder.
* In popup UI, set server URL to `http://localhost:8080`.

---

## 💡 Example Usage

### Summarize YouTube

1. Open any YouTube video.
2. Click extension → “Summarize”.
3. See a concise summary of the transcript.

### Translate a webpage

1. Select text on any website.
2. Click extension → “Translate”.
3. Choose target language → get translation instantly.

### Agentic Stock Research

1. Enter stock ticker (e.g., `AAPL`) and days (e.g., `30`).
2. Click **Run Research**.
3. The agent will:

   * Decide it needs to call the `news_vs_price` tool.
   * Fetch recent news + prices.
   * Reflect and provide a **final analysis**.
4. See full transcript (user → LLM plan → tool result → final insight).

---

## 🎯 Why This Matters

This project demonstrates **Agentic AI in action**:

* LLM isn’t just answering directly.
* It **plans, calls external tools, and reasons step-by-step**.
* Useful pattern for building AI apps that need **reliable, verifiable outputs** (finance, research, monitoring).