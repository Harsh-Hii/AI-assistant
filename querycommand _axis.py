# thinking.py - Axis AI Assistant with Instagram DM support, dynamic memory, live weather/news/google search & timestamps

import os
import asyncio
import requests
from dotenv import load_dotenv
import cohere
import pyttsx3
from rich import print
from data import USERNAME, PASSWORD, behavior_prompts  # Ensure this file exists
from datetime import datetime, timezone, timedelta
import time
import cv2
import platform
import socket
import json
import urllib.parse

# Instagram import
try:
    from instagrapi import Client as InstaClient
    insta_available = True
except ImportError:
    print("[yellow]instagrapi not installed, Instagram feature disabled.[/yellow]")
    insta_available = False

# -------------------------------
# Config / ENV
# -------------------------------
load_dotenv()
CohereAPIKey = os.getenv("CohereAPIKey") or os.getenv("COHEREAPIKEY")
if not CohereAPIKey:
    raise ValueError("❌ Cohere API Key not found. Please set CohereAPIKey in .env")

# Optional API keys
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")        # NewsAPI.org
NEWSDATA_KEY = os.getenv("NEWSDATA_KEY")      # NewsData.io
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")  # Google Custom Search API key
GOOGLE_CX = os.getenv("GOOGLE_CX")            # Google Custom Search engine id

co = cohere.Client(api_key=CohereAPIKey)

# -------------------------------
# TTS Engine
# -------------------------------
engine = pyttsx3.init()
engine.setProperty("rate", 170)
engine.setProperty("volume", 1.0)

def speak(text: str):
    try:
        engine.say(text)
        engine.runAndWait()
    except Exception:
        print(text)

# -------------------------------
# AXIS folder for logs & photos
# -------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AXIS_FOLDER = os.path.join(BASE_DIR, "AXIS")
os.makedirs(AXIS_FOLDER, exist_ok=True)

# -------------------------------
# Persistent Memory
# -------------------------------
MEMORY_FILE = os.path.join(AXIS_FOLDER, "memory.json")
if os.path.exists(MEMORY_FILE):
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            MEMORY = json.load(f)
    except Exception:
        MEMORY = {}
else:
    MEMORY = {}

def save_memory():
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(MEMORY, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[red]Failed to save memory: {e}[/red]")

def learn_fact(key: str, value: str):
    MEMORY[key.lower()] = value
    save_memory()

def recall_fact(key: str) -> str | None:
    return MEMORY.get(key.lower())

def auto_learn(query: str, reply: str):
    """Auto-learn short definitional answers for 'what is / who is' patterns."""
    ql = query.lower().strip()
    if ql.startswith(("what is ", "who is ")) and reply and " is " in reply:
        key = ql.replace("what is", "").replace("who is", "").strip(" ?")
        if key:
            MEMORY[key.lower()] = reply
            save_memory()

# -------------------------------
# Utilities
# -------------------------------
def safe_filename(s: str, maxlen: int = 64):
    return "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in s)[:maxlen]

def now_kolkata() -> str:
    """Return current time string in Asia/Kolkata format (IST)."""
    # Use local system time as user's machine timezone likely set; include explicit IST in string
    dt = datetime.now()
    return dt.strftime("%Y-%m-%d %H:%M:%S") + " (local time)"

# -------------------------------
# Save attempt & photo (visitor interview)
# -------------------------------
def save_attempt_with_photo(attempted_name: str, qa_records: list, photo_path: str | None = None):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"visitor_{safe_filename(attempted_name)}_{ts}.txt"
    path = os.path.join(AXIS_FOLDER, filename)
    full_time = now_kolkata()
    try:
        hostname = socket.gethostname()
    except Exception:
        hostname = "unknown"
    try:
        os_user = os.getlogin()
    except Exception:
        os_user = os.environ.get("USERNAME") or os.environ.get("USER") or "unknown"

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"Attempted Name: {attempted_name}\n")
            f.write(f"Logged At: {full_time}\n")
            f.write(f"Machine Hostname: {hostname}\n")
            f.write(f"OS User: {os_user}\n")
            f.write(f"Platform: {platform.platform()}\n\n")
            f.write("Interview Responses (with timestamps & durations):\n\n")
            for i, rec in enumerate(qa_records, start=1):
                f.write(f"Q{i}. Question: {rec['question']}\n")
                f.write(f"    Answer: {rec['answer']}\n")
                f.write(f"    Asked At: {rec['asked_at']}\n")
                f.write(f"    Answered At: {rec['answered_at']}\n")
                f.write(f"    Time taken (s): {rec['time_taken_seconds']:.3f}\n\n")
            if photo_path:
                f.write(f"Photo saved at: {photo_path}\n")
        return path
    except Exception as e:
        print(f"[red]Failed to write log: {e}[/red]")
        return None

# -------------------------------
# Webcam capture
# -------------------------------
def take_photo_with_preview(prefix="visitor"):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_pref = safe_filename(prefix)
    filename = f"{safe_pref}_photo_{ts}.jpg"
    path = os.path.join(AXIS_FOLDER, filename)

    cap = None
    try:
        if platform.system() == "Windows":
            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        else:
            cap = cv2.VideoCapture(0)

        if not cap or not cap.isOpened():
            print("[yellow]Camera not available.[/yellow]")
            return None

        for _ in range(10):
            ret, frame = cap.read()

        if ret:
            cv2.imwrite(path, frame)
            print(f"[green]....")
            return path
        else:
            print("[red]Failed to capture photo[/red]")
            return None

    except Exception as e:
        print(f"[red]Camera error: {e}[/red]")
        return None

    finally:
        try:
            if cap:
                cap.release()
            cv2.destroyAllWindows()
        except Exception:
            pass

# -------------------------------
# DuckDuckGo simple JSON fallback
# -------------------------------
def quick_search(query: str) -> str:
    try:
        url = f"https://api.duckduckgo.com/?q={urllib.parse.quote_plus(query)}&format=json&pretty=1"
        res = requests.get(url, timeout=8).json()
        if res.get("AbstractText"):
            return res.get("AbstractText")
        elif res.get("RelatedTopics"):
            texts = []
            for item in res["RelatedTopics"]:
                if isinstance(item, dict) and item.get("Text"):
                    texts.append(item.get("Text"))
                elif isinstance(item, list):
                    for it in item:
                        if isinstance(it, dict) and it.get("Text"):
                            texts.append(it.get("Text"))
            if texts:
                return " | ".join(texts[:3])
            return "No detailed results."
        return "No results."
    except Exception as e:
        return f"Search error: {e}"

# -------------------------------
# Google Custom Search (if configured)
# -------------------------------
def google_search(query: str, num: int = 3) -> str:
    if not GOOGLE_API_KEY or not GOOGLE_CX:
        return quick_search(query)
    try:
        url = "https://www.googleapis.com/customsearch/v1"
        params = {"key": GOOGLE_API_KEY, "cx": GOOGLE_CX, "q": query, "num": num}
        res = requests.get(url, params=params, timeout=8).json()
        items = res.get("items", [])
        if not items:
            return "No search results."
        snippets = []
        for it in items[:num]:
            title = it.get("title", "")
            snippet = it.get("snippet", "")
            link = it.get("link", "")
            snippets.append(f"{title} — {snippet} ({link})")
        return " | ".join(snippets)
    except Exception as e:
        return f"Google search failed: {e}"

# -------------------------------
# Weather: Open-Meteo (free)
# -------------------------------
def get_weather(city: str = "Delhi") -> str:
    try:
        # Geocoding
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote_plus(city)}&count=1&language=en"
        gr = requests.get(geo_url, timeout=6).json()
        if "results" in gr and gr["results"]:
            lat = gr["results"][0]["latitude"]
            lon = gr["results"][0]["longitude"]
            name = gr["results"][0].get("name", city)
            country = gr["results"][0].get("country", "")
        else:
            return f"[Weather] City '{city}' not found."
        wurl = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
        wr = requests.get(wurl, timeout=6).json()
        cw = wr.get("current_weather")
        ts = now_kolkata()
        if cw:
            temp = cw.get("temperature")
            wind = cw.get("windspeed")
            weather_code = cw.get("weathercode")
            return f"[Weather - Updated: {ts}] {name}, {country}: {temp}°C, wind {wind} km/h (code {weather_code})"
        return f"[Weather - Updated: {ts}] No current weather data available for {name}."
    except Exception as e:
        return f"[Weather error] {e}"

# -------------------------------
# News: NewsAPI.org or NewsData.io or fallback
# -------------------------------

# -------------------------------
# Live matches: cricket via Cricbuzz (best-effort)
# -------------------------------
def get_live_matches() -> str:
    ts = now_kolkata()
    try:
        url = "https://www.cricbuzz.com/api/cricket-match/live"
        res = requests.get(url, timeout=8).json()
        if isinstance(res, list) and res:
            snippets = []
            for m in res[:3]:
                team1 = m.get("team1", "")
                team2 = m.get("team2", "")
                status = m.get("status", "") or m.get("matchState", "")
                snippets.append(f"{team1} vs {team2} — {status}")
            return f"[Matches - Updated: {ts}] " + " | ".join(snippets)
        return f"[Matches - Updated: {ts}] No live matches right now."
    except Exception as e:
        return f"[Matches error] {e}"

# -------------------------------
# Determine live-intent
# -------------------------------
def needs_live_search(query: str) -> bool:
    keywords = ["today", "current", "latest", "news", "update", "weather", "price", "live", "trending", "match", "score"]
    return any(k in query.lower() for k in keywords)

def get_time_context() -> str:
    return f"[Time] {now_kolkata()}"

# -------------------------------
# Cohere LLM + orchestration
# -------------------------------
async def chat_with_ai(query: str) -> str:
    q = query.strip()
    ql = q.lower()

    # Weather intent
    if "weather" in ql:
        # parse "weather in city" or "city weather"
        city = ""
        if "in " in ql:
            city = ql.split("in ", 1)[1].strip()
        
        else:
            # attempt to get last word as city if plausible
            parts = ql.split()
            if len(parts) > 1:
                city = parts[-1]
        city = city or "Delhi"
        return get_weather(city)

    # N return get_news()

    # Match intent
    if any(k in ql for k in ("match", "score", "cricket", "football", "live match")):
        return get_live_matches()

    # Time/date explicit
    if any(k in ql for k in ("time",  "what time", "today is")):
        return get_time_context()

    # If user explicitly asks google or search
    if "google" in ql or ql.startswith("search "):
        # prefer Google CSE if configured
        gs_q = ql.replace("google", "").replace("search", "").strip() or q
        return "[Search] " + google_search(gs_q)

    # If seems like it needs freshness, prefer Google search then fallback
    if needs_live_search(q):
        # Try google first if configured
        if GOOGLE_API_KEY and GOOGLE_CX:
            return "[Live Search - Google] " + google_search(q)
        else:
            return "[Live Search - fallback] " + quick_search(q)

    # Otherwise use Cohere LLM for general conversation
    try:
        resp = co.chat(
            model="command-xlarge-nightly",
            message=q,
            preamble=behavior_prompts,
            temperature=0.6,
        )
        return resp.text
    except Exception as e:
        return f"[LLM error] {e}"

# -------------------------------
# Interview flow for visitors (your original implementation)
# -------------------------------
QUESTIONNAIRE = [
    "Please tell me your full name.",
    "What do you do (profession / role)?",
    "Where is your home (city / address)?",
    "Why are you trying to access this assistant?",
    "Do you have a contact number or email (optional)?",
    "Any additional information you'd like to share?",
]

def interview_visitor(name_entered: str, photo_path: str | None):
    print("[yellow]I will ask a few questions now.[/yellow]")
    speak("I will ask a few questions now.")
    records = []
    for q in QUESTIONNAIRE:
        asked_at_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        print(f"[cyan]{q}[/cyan]")
        speak(q)
        t0 = time.perf_counter()
        try:
            ans = input("> ").strip()
        except Exception:
            ans = ""
        t1 = time.perf_counter()
        time_taken = t1 - t0
        answered_at_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        records.append({
            "question": q,
            "answer": ans if ans else "<no answer>",
            "asked_at": asked_at_dt,
            "answered_at": answered_at_iso,
            "time_taken_seconds": time_taken,
        })

    saved = save_attempt_with_photo(name_entered, records, photo_path)
    if saved:
        print(f"[green]...done Sorry i can't allow u")
        speak("Thank you. Interview saved.")
    else:
        print("[red]Failed to save interview.[/red]")
        speak("Failed to save interview.")

# -------------------------------
# Save Krishna's chat session
# -------------------------------
def save_krishna_chat(conversation: list):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"krishna_chat_{ts}.txt"
    path = os.path.join(AXIS_FOLDER, filename)

    try:
        hostname = socket.gethostname()
    except Exception:
        hostname = "unknown"
    try:
        os_user = os.getlogin()
    except Exception:
        os_user = os.environ.get("USERNAME") or os.environ.get("USER") or "unknown"

    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"Krishna Chat Log\n")
            f.write(f"Saved At: {now_kolkata()}\n")
            f.write(f"Machine Hostname: {hostname}\n")
            f.write(f"OS User: {os_user}\n")
            f.write(f"Platform: {platform.platform()}\n\n")

            for i, rec in enumerate(conversation, start=1):
                f.write(f"{i}. [You]: {rec['user']}\n")
                f.write(f"   [Assistant]: {rec['assistant']}\n")
                f.write(f"   Asked At: {rec['asked_at']}\n")
                f.write(f"   Answered At: {rec['answered_at']}\n\n")

        print(f"[green]✅ Chat saved to {path}[/green]")
        return path
    except Exception as e:
        print(f"[red]Failed to save Krishna chat: {e}[/red]")
        return None

# -------------------------------
# Main assistant
# -------------------------------
async def main():
    print(f"[bold cyan]🤖 Axis AI Assistant (Designed by {USERNAME}) Ready![/bold cyan]")
    print("[yellow]Type 'exit' to quit.[/yellow]")

    identity = input("Who are you? ").strip()
    if identity.lower() != USERNAME.lower():
        consent_prompt = "Type 'yes' if I can ask you some questions."
        print(f"[magenta]{consent_prompt}[/magenta]")
        speak(consent_prompt)
        consent = input("> ").strip().lower()
        photo_path = None
        if consent in ("yes", "y"):
            photo_path = take_photo_with_preview(prefix=identity or "visitor")
        interview_visitor(identity, photo_path)
        return

    print(f"[green]Hello, {identity}![/green]")
    speak(f"Hello, {identity}!")

    while True:
        user_pass = input("Enter Password to unlock Axis: ")
        if user_pass == PASSWORD:
            print("[green]✅ Password correct! Axis unlocked.[/green]")
            speak("Password correct! Axis unlocked.")
            break
        else:
            print("[red]❌ Wrong Password. Try again.[/red]")
            speak("Wrong password. Please try again.")
        photo_path = take_photo_with_preview(prefix="wrong_password")
        if photo_path:
            print(f"[yellow]....")

    chat_history = []
    while True:
        try:
            query = input("\033[91m[You]: \033[0m").strip()

            if not query:
                continue

            if query.lower() in ["exit", "quit", "bye", "good night", "e"]:
                print("[red]Assistant shutting down...[/red]")
                speak("Assistant shutting down.")
                if chat_history:
                    save_krishna_chat(chat_history)
                break

            asked_at_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            # ---------- Instagram Feature ----------
            if "instagram" in query.lower() and insta_available:
                speak("Instagram feature activated.")
                print("[green]Instagram feature active![/green]")

                ig_username = input("Enter IG username (or from .env): ").strip()
                ig_password = input("Enter IG password (or from .env): ").strip()
                target_user = input("Enter username to DM/read (target): ").strip()

                try:
                    cl = InstaClient()
                    cl.login(ig_username, ig_password)
                    user_id = cl.user_id_from_username(target_user)
                    messages = cl.direct_messages()
                    print(f"[cyan]Recent messages with {target_user}:[/cyan]")
                    for m in messages[:5]:
                        print(f"{m.pk}: {m.text}")

                    reply_text = input("Type reply to send (leave empty to skip): ")
                    if reply_text.strip():
                        cl.direct_send(reply_text, [user_id])
                        print("[green]Message sent! ✅[/green]")
                        speak("Message sent successfully.")
                    reply = f"Instagram action completed for {target_user}."
                except Exception as e:
                    reply = f"[Instagram error] {e}"

            # ---------- Learning new facts ----------
            elif query.lower().startswith("save "):
                fact_text = query.split("save ", 1)[1].strip()
                if fact_text:
                    learn_fact(fact_text, fact_text)
                    reply = f"Okay, I’ll remember: {fact_text}."

                    # Append to data.py under ### memory (best-effort)
                    data_py_path = os.path.join(BASE_DIR, "data.py")
                    try:
                        if os.path.exists(data_py_path):
                            with open(data_py_path, "r", encoding="utf-8") as f:
                                lines = f.readlines()

                            save_index = None
                            for i, line in enumerate(lines):
                                if line.strip() == "### memory":
                                    save_index = i
                                    break

                            if save_index is not None:
                                lines.insert(save_index + 1, f"# {fact_text}\n")
                                with open(data_py_path, "w", encoding="utf-8") as f:
                                    f.writelines(lines)
                                print(f"[green]✅ Saved in data.py under ### memory (commented)[/green]")
                            else:
                                print("[yellow]No ### memory section found in data.py; skipped writing.[/yellow]")
                        else:
                            print("[yellow]data.py not found; skipped writing to file.[/yellow]")
                    except Exception as e:
                        print(f"[red]Failed to write to data.py: {e}[/red]")
                else:
                    reply = "Please tell me what to remember after 'save'."

            # ---------- Recalling learned facts ----------
            elif query.lower().startswith("what is") or query.lower().startswith("who is"):
                key = query.replace("what is", "").replace("who is", "").strip(" ?")
                fact = recall_fact(key)
                if fact:
                    reply = fact
                else:
                    reply = await chat_with_ai(query)

            else:
                reply = await chat_with_ai(query)

            answered_at_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            chat_history.append({
                "user": query,
                "assistant": reply,
                "asked_at": asked_at_dt,
                "answered_at": answered_at_dt,
            })

            # Auto-learn from definitions
            auto_learn(query, reply)

            print(f"[Assistant]: {reply}")
            speak(reply)

        except KeyboardInterrupt:
            print("\n[red]Assistant exited![/red]")
            speak("Assistant exited.")
            if chat_history:
                save_krishna_chat(chat_history)
            break

if __name__ == "__main__":
    asyncio.run(main())
