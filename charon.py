import os
import sys
import logging
import eel
import threading
import asyncio
from dotenv import load_dotenv

# 🔊 Sound
from templates.sound import playAssitantSound

# 🧠 LiveKit & AI
from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions
from livekit.plugins import google, noise_cancellation
from livekit.agents.llm.realtime import RealtimeError

# 📌 Prompts
from charondata import behavior_prompts, Reply_prompts

# 🛠️ Tools
from google_search import google_search, time_date
from whether import get_weather
from tools import (
    open, reminder, run_mrt_scan, type_in_notepad, smart_reminder_from_text,
    close, storage_status, folder_file, close_app_by_name, close_current_active_app,
    play_youtube, whatsapp_msg, TakePhoto, TakeScreenshot, system_time, battery_status,
    system_analysis, LockSystem, RestartSystem, ShutdownSystem
)
from file import Play_file, open_app_start_menu
from mouse import (
    move_cursor_tool, mouse_click_tool, scroll_cursor_tool,
    type_text_tool, press_key_tool, swipe_gesture_tool,
    press_hotkey_tool, volume_tool
)

# 🌱 Load environment variables
load_dotenv()

# -------------------------------
# Import chat engine from axis_inputbox
# -------------------------------
import cohere
import pyttsx3
import requests
import urllib.parse
from datetime import datetime
from data import USERNAME, PASSWORD, behavior_prompts

CohereAPIKey = os.getenv("CohereAPIKey") or os.getenv("COHEREAPIKEY")
co = cohere.Client(api_key=CohereAPIKey)

# 🗣️ TTS setup
engine = pyttsx3.init()
engine.setProperty("rate", 170)
engine.setProperty("volume", 1.0)

def speak(text):
    try:
        engine.say(text)
        engine.runAndWait()
    except Exception:
        print(text)

# -------------------------------
# Simple helpers
# -------------------------------
def now_kolkata():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def quick_search(query):
    try:
        url = f"https://api.duckduckgo.com/?q={urllib.parse.quote_plus(query)}&format=json"
        res = requests.get(url, timeout=6).json()
        if res.get("AbstractText"):
            return res["AbstractText"]
        elif res.get("RelatedTopics"):
            topics = [t.get("Text") for t in res["RelatedTopics"] if isinstance(t, dict) and t.get("Text")]
            return " | ".join(topics[:3])
        return "No results."
    except Exception as e:
        return f"Search error: {e}"

def needs_live_search(q):
    keys = ["today", "latest", "news", "weather", "live", "update", "current"]
    return any(k in q.lower() for k in keys)

# -------------------------------
# Cohere-based chat engine
# -------------------------------
async def chat_with_ai(query: str) -> str:
    q = query.strip().lower()

    if "weather" in q:
        city = "Delhi"
        if "in " in q:
            city = q.split("in ", 1)[1]
        return get_weather(city)

    if "google" in q or q.startswith("search "):
        return google_search(q)

    if needs_live_search(q):
        return quick_search(q)

    try:
        resp = co.chat(
            model="command-xlarge-nightly",
            message=query,
            preamble=behavior_prompts,
            temperature=0.6,
        )
        return resp.text
    except Exception as e:
        return f"[Error] {e}"

# -------------------------------
# Safe Generate Reply (Fix)
# -------------------------------
async def safe_generate_reply(session, instructions):
    """Retries generate_reply up to 3 times with timeout and error handling."""
    for attempt in range(3):
        try:
            return await asyncio.wait_for(
                session.generate_reply(instructions=instructions),
                timeout=20  # ⏱️ 20s timeout
            )
        except asyncio.TimeoutError:
            print(f"[Retry {attempt+1}] Reply generation timed out — retrying...")
            await asyncio.sleep(2)
        except RealtimeError as e:
            print(f"[RealtimeError] {e}")
            await asyncio.sleep(3)
    print("⚠️ Failed to generate reply after 3 retries.")
    return None

# -------------------------------
# LiveKit Agent (adds tools)
# -------------------------------
class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=behavior_prompts,
            tools=[
                google_search, time_date, get_weather,
                TakePhoto, TakeScreenshot, run_mrt_scan, system_time,
                close_app_by_name, type_in_notepad, smart_reminder_from_text,
                storage_status, reminder, close_current_active_app,
                open_app_start_menu, close, whatsapp_msg, folder_file,
                Play_file, move_cursor_tool, mouse_click_tool,
                scroll_cursor_tool, type_text_tool, press_key_tool,
                press_hotkey_tool, volume_tool, swipe_gesture_tool,
                open, LockSystem, RestartSystem, ShutdownSystem,
                system_analysis, battery_status, play_youtube
            ]
        )

# 🎙️ LiveKit entrypoint
@eel.expose
async def entrypoint(ctx: agents.JobContext):
    # ✅ Fixed version: removed unsupported manual_function_calls argument
    session = AgentSession(
        llm=google.beta.realtime.RealtimeModel(voice="Charon")
    )

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
            video_enabled=True
        ),
    )
    await ctx.connect()

    # 🕓 Wait for the session to stabilize before replying
    await asyncio.sleep(2)

    # ✅ Use safe wrapper with retry
    await safe_generate_reply(session, Reply_prompts)

# -------------------------------
# 🌐 Eel Chat Box Functionality
# -------------------------------
@eel.expose
def axis_chat(query: str):
    """Frontend will send a message here; returns AI response."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    reply = loop.run_until_complete(chat_with_ai(query))
    speak(reply)
    return reply

# -------------------------------
# 🚀 Main Application
# -------------------------------
def handle_async_exception(loop, context):
    msg = context.get("exception", context["message"])
    print(f"⚠️ Async error ignored: {msg}")

loop = asyncio.get_event_loop()
loop.set_exception_handler(handle_async_exception)

if __name__ == "__main__":
    sys.argv = ["axis.py", "console"]
    eel.init("AXIS")

    playAssitantSound()

    # Launch local web UI (Edge)
    os.system('start msedge.exe --app="http://localhost:5500/index.html"')

    eel_thread = threading.Thread(
        target=lambda: eel.start('index.html', mode=None, host='localhost', block=True),
        daemon=True
    )
    eel_thread.start()

    # Reduce log spam
    logging.getLogger("livekit.agents").setLevel(logging.WARNING)

    # Run LiveKit agent
    agents.cli.run_app(
        agents.WorkerOptions(entrypoint_fnc=entrypoint)
    )
