import os
import sys
import threading
import asyncio
import signal
import webbrowser
from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from dotenv import load_dotenv
import eel
from livekit import agents
from charon import entrypoint
from axis_inputbox import chat_with_ai
from templates.sound import playAssitantSound, mess_sound, mic

# 🌱 Load environment variables
load_dotenv()

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = "supersecretkey"

USERNAME = "krishna"
PASSWORD = "2222"

console_running = False
eel_thread = None
livekit_thread = None

@app.route("/", methods=["GET", "POST"])
def login():
    global console_running, eel_thread, livekit_thread

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == USERNAME and password == PASSWORD:
            session["logged_in"] = True

            threading.Thread(target=playAssitantSound, daemon=True).start()

            if not console_running:
                console_running = True
                print("🚀 Launching AXIS instantly...")

                threading.Thread(target=run_eel, daemon=True).start()
                threading.Thread(target=run_livekit, daemon=True).start()

            # ✅ Don’t open browser again here — redirect in the same tab
            return redirect(url_for("home"))
        else:
            return render_template("login.html", error="❌ Wrong username or password!")

    if session.get("logged_in"):
        return redirect(url_for("home"))
    return render_template("login.html")


@app.route("/index")
def home():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return render_template("index.html")

mic_muted = False
# ---- Global flag for pause ----
is_paused = False
@app.route("/lock")
def lock():
    """Lock console: pause + mute mic."""
    global is_paused, mic_muted
    is_paused = True
    mic_muted = True
    print("⏸️ Console paused — Mic muted — AXIS locked.")
    return render_template("lock.html")


@app.route("/unlock", methods=["POST"])
def unlock():
    """Unlock console: resume + unmute mic."""
    global is_paused, mic_muted
    data = request.get_json()
    password = data.get("password", "").strip()

    if password == PASSWORD:
        is_paused = False
        mic_muted = False
        print("▶️ Console resumed — Mic unmuted — AXIS unlocked.")
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "error": "❌ Wrong password!"})


@app.route("/ask", methods=["POST"])
def ask():
    if not session.get("logged_in"):
        return jsonify({"answer": "⚠️ Please log in first!"})

    data = request.get_json()
    user_text = data.get("text", "").strip()
    if not user_text:
        return jsonify({"answer": "Please type something."})

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    reply = loop.run_until_complete(chat_with_ai(user_text))
    loop.close()

    threading.Thread(target=mess_sound, daemon=True).start()

    return jsonify({"answer": reply})


@app.route("/logout")
def logout():
    global console_running
    session.clear()
    redirect(url_for("login"))
    threading.Thread(target=mic, daemon=True).start()

    if console_running:
        console_running = False
        # redirect(url_for("login"))
        print("🛑 Shutting down AXIS instantly...")
        stop_console_processes()

        # return redirect(url_for("login"))
    return redirect(url_for("login"))

# -------------------------------
# Core Functions
# -------------------------------

def open_browser():
    """Open Flask interface instantly."""
    try:
        webbrowser.open("http://127.0.0.1:5000")
    except:
        pass


def run_flask():
    """Run Flask web server (immediate)."""
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)


def run_eel():
    """Run Eel console GUI asynchronously."""
    try:
        eel.init("AXIS")
        threading.Thread(target=playAssitantSound, daemon=True).start()
        eel.start("index.html", mode=None, port=5500, block=True)
    except Exception as e:
        print(f"[EEL stopped] {e}")


def run_livekit():
    """Run LiveKit agent backend."""
    try:
        sys.argv = ["axis.py", "console"]
        agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))
    except Exception as e:
        print(f"[LiveKit stopped] {e}")


def stop_console_processes():
    """Graceful stop for console processes."""
    try:
        eel._shutdown()
    except Exception:
        pass
    try:
        os.kill(os.getpid(), signal.SIGTERM)
    except Exception:
        pass
import time

# -------------------------------
# Entry point
# -------------------------------
if __name__ == "__main__":
    # Run Flask server instantly
    threading.Thread(target=run_flask, daemon=True).start()
    print("✅ AXIS started instantly — no delay at all.http://127.0.0.1:5000")
    

    # Keep alive
    try:
        while True:
            time.sleep(0.5)
            # pass
    except KeyboardInterrupt:
        stop_console_processes()
