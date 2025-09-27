import os
import math
from datetime import datetime, timedelta
from typing import List, Optional

import pandas as pd
import yfinance as yf
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from google import genai
from google.genai import types

# =========================
# Setup
# =========================

# Load environment variables
load_dotenv()
os.environ["GEMINI_API_KEY"] = os.environ.get("GEMINI_API_KEY")

# Initialize FastAPI
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Gemini client
try:
    client = genai.Client()
except Exception:
    client = None

# Helper functions -------------------
def llm_small(text: str, max_chars: int = 3500) -> str:
    """Wrapper to call Gemini with truncation + error handling."""
    if not client:
        return f"[LLM disabled] {text[:500]}"
    safe_text = text[-max_chars:]  # keep last chunk only
    try:
        r = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=safe_text,
            config=types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_budget=0)
            ),
        )
        return (r.text or "").strip()
    except Exception as e:
        if "UNAVAILABLE" in str(e) or "503" in str(e):
            return "[LLM busy] Gemini service is overloaded. Please retry in a minute."
        return f"[LLM error] {e}"


def get_ticker_info(ticker: str, days: int = 30) -> str:
    """Return quick snapshot of ticker: latest close, % change, range."""
    t = yf.Ticker(ticker)
    start = (datetime.utcnow() - timedelta(days=days)).date()
    end = datetime.utcnow().date()
    hist = t.history(start=str(start), end=str(end), auto_adjust=False)

    if hist.empty:
        return f"No price data available for {ticker}."

    closes = hist["Close"]
    closes.index = closes.index.tz_localize(None)

    latest = closes.iloc[-1]
    change_pct = (latest - closes.iloc[0]) / closes.iloc[0] * 100
    high, low = closes.max(), closes.min()

    return (
        f"{ticker.upper()} Price Info (last {days}d):\n"
        f"- Latest close: {latest:.2f}\n"
        f"- Change over {days}d: {change_pct:+.2f}%\n"
        f"- High: {high:.2f}, Low: {low:.2f}"
    )


def tool_summarize_news(headline: str) -> str:
    """Use Gemini to expand a news headline into a short explanation."""
    if not client:
        return f"[LLM disabled] {headline}"
    try:
        prompt = f"Expand this headline into a 1-2 sentence summary:\n\n{headline}"
        r = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_budget=0)
            ),
        )
        return (r.text or "").strip()
    except Exception as e:
        return f"[summary error] {e}"



# =========================
# Summarize/Translate Endpoints (original functionality)
# =========================
class TextRequest(BaseModel):
    text: str


@app.post("/summarize")
def summarize(req: TextRequest):
    prompt = f"Summarize this text in 3-4 sentences:\n{req.text}"
    if not client:
        return {"summary": f"[LLM disabled] {req.text[:100]}"}
    r = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        ),
    )
    return {"summary": r.text or ""}


@app.post("/translate")
def translate(req: TextRequest):
    prompt = f"Translate this text into French:\n{req.text}"
    if not client:
        return {"translation": f"[LLM disabled] {req.text[:100]}"}
    r = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_budget=0)
        ),
    )
    return {"translation": r.text or ""}


# =========================
# Agentic demo: Multi-step Research (news ↔ price)
# =========================

class AgentTurn(BaseModel):
    role: str  # "user" | "assistant" | "tool"
    content: str
    tool_name: Optional[str] = None


class AgentRequest(BaseModel):
    query: str
    ticker: str = "AAPL"
    days: int = 30
    turns: List[AgentTurn] = []


def fetch_company_news(symbol: str, limit: int = 10) -> list[dict]:
    """Return normalized Yahoo Finance news items."""
    try:
        t = yf.Ticker(symbol)
        raw = t.news or []
        items: list[dict] = []
        for it in raw:
            c = it.get("content") or {}
            title = c.get("title") or it.get("title") or c.get("summary")
            url = (
                (c.get("clickThroughUrl") or {}).get("url")
                or (c.get("canonicalUrl") or {}).get("url")
                or it.get("link")
                or it.get("url")
            )
            provider = (
                (c.get("provider") or {}).get("displayName")
                or it.get("publisher")
                or (it.get("provider") or {}).get("name")
                or ""
            )
            pub = (
                c.get("pubDate")
                or c.get("displayTime")
                or it.get("providerPublishTime")
                or it.get("published_at")
            )

            dt = None
            if isinstance(pub, (int, float)):
                try:
                    dt = datetime.utcfromtimestamp(int(pub)).date()
                except Exception:
                    pass
            elif isinstance(pub, str):
                try:
                    dt = datetime.fromisoformat(pub.replace("Z", "")).date()
                except Exception:
                    pass

            if title and url:
                items.append(
                    {"title": title, "url": url, "provider": provider, "date": dt}
                )
        return items[:limit]
    except Exception as e:
        return [{"title": f"[news fetch error] {e}", "url": "", "provider": "", "date": None}]


def tool_news_vs_price(ticker: str, days: int = 30) -> str:
    """
    Link recent company news headlines with stock price movements.
    - Fetches last N days of news via Yahoo Finance.
    - Fetches historical OHLC data via yfinance.
    - Aligns each news headline with the nearest available trading day price.
    - Returns a Markdown table with Date | Close | % Change | Headline.
    """

    # --- 1. Fetch news ---
    news_items = fetch_company_news(ticker, limit=15)

    # --- 2. Fetch stock history ---
    t = yf.Ticker(ticker)
    start = (datetime.utcnow() - timedelta(days=days + 3)).date()
    end = datetime.utcnow().date()
    hist = t.history(start=str(start), end=str(end), auto_adjust=False)

    # Get closing prices
    closes = hist["Close"].round(2)

    # FIX: Drop timezone info so comparisons work (tz-naive)
    closes.index = closes.index.tz_localize(None)

    # Daily percent change
    pct = closes.pct_change().round(2) * 100

    # --- 3. Link news with prices ---
    rows = []
    for it in news_items:
        d = it.get("date")  # a datetime.date from fetch_company_news
        close, change = float("nan"), float("nan")

        if d:
            dt = pd.to_datetime(str(d))

            # Find nearest available trading day (avoids KeyError on weekends/holidays)
            idx = closes.index.get_indexer([dt], method="nearest")[0]
            if idx != -1:
                close = float(closes.iloc[idx])
                change = float(pct.iloc[idx]) if idx < len(pct) else 0.0

        rows.append(
            (str(d) if d else "-", it["title"], close, change, it.get("url"))
        )

    # --- 4. Build Markdown table ---
    out = [
        f"# News vs Price — {ticker.upper()} (last {days}d)",
        "Date | Close | % Change | Headline",
        "--- | ---:| ---:| ---",
    ]

    for d, title, close, change, url in rows:
        cs = "" if math.isnan(close) else f"{close:.2f}"
        ch = "" if math.isnan(change) else f"{change:.2f}%"
        link = f"[{title}]({url})" if url else title
        out.append(f"{d} | {cs} | {ch} | {link}")

    return "\n".join(out)



AGENT_SYS = """You are an agentic planner.
If you need stock news and prices, request the tool 'news_vs_price'.
Reply in JSON like: {"tool":"news_vs_price","args":{"ticker":"AAPL","days":30}}
Otherwise reply with the final analysis in plain text.
"""


import re, json

@app.post("/agent")
def agent(req: AgentRequest):
    turns = list(req.turns or [])
    turns.append(AgentTurn(role="user", content=req.query))
    transcript = turns[:]
    # --- Add ticker info snapshot ---
    info = get_ticker_info(req.ticker, req.days)
    transcript.append(AgentTurn(role="tool", tool_name="ticker_info", content=info))

    # --- Step 1: LLM decides what to do ---
    packed_history = "\n\n".join(
        [f"{t.role.upper()}: {t.content[:400]}" for t in transcript]
    )
    plan = llm_small(f"{AGENT_SYS}\n\nConversation so far:\n{packed_history}\n\nYour turn:")

    # --- Extract tool call if present ---
    tool_name, tool_args = None, {}
    match = re.search(r"\{.*\}", plan, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            tool_name = obj.get("tool")
            tool_args = obj.get("args") or {}
        except Exception as e:
            print("JSON parse error:", e, "from plan:", plan)

    if tool_name == "news_vs_price":
        # --- Run tool ---
        try:
            result = tool_news_vs_price(**tool_args)
        except Exception as e:
            result = f"[tool error] {type(e).__name__}: {e}"
        transcript.append(
            AgentTurn(role="tool", tool_name="news_vs_price", content=result)
        )

        # --- Step 2: Reflect with tool result ---
        truncated_tool_output = "\n".join(result.splitlines()[:12])
        packed_history = "\n\n".join(
            [f"{t.role.upper()}: {t.content[:400]}" for t in transcript[:-1]]
            + [f"TOOL (truncated): {truncated_tool_output}"]
        )
        
        reflection_prompt = (
            f"{AGENT_SYS}\n\nConversation so far:\n{packed_history}\n\n"
            f"Summarize insights from the tool result. "
            f"Focus only on **{req.ticker.upper()} related headlines** or directly relevant market news. "
            f"Ignore unrelated articles (e.g., skincare, sports, generic commentary). "
            f"For each {req.ticker.upper()} related headline, explain how it might connect "
            f"to stock price movement. "
            "Be concise and analytical, but do not reprint the full table."
        )

        final_answer = llm_small(reflection_prompt)
        transcript.append(AgentTurn(role="assistant", content=final_answer))

    else:
        # No tool call → use the original plan as final answer
        transcript.append(AgentTurn(role="assistant", content=plan))

    # --- Build transcript for UI ---
    md = ["# Agent Transcript"]
    for t in transcript:
        if t.role == "user":
            md.append(f"**User:** {t.content}")
        elif t.role == "assistant":
            md.append(f"**Assistant:** {t.content}")
        elif t.role == "tool":
            md.append(
                f"**Tool `{t.tool_name}` Result (truncated):**\n\n```\n"
                + "\n".join(t.content.splitlines()[:12])
                + ("\n... (truncated)" if len(t.content.splitlines()) > 12 else "")
                + "\n```"
            )

    return {"pretty": "\n\n".join(md), "turns": [t.dict() for t in transcript]}
