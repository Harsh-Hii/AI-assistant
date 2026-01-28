const sendBtn = document.getElementById("sendBtn");
const messageBox = document.getElementById("messageBox");
const chatLog = document.getElementById("chatLog");
const micBtn = document.getElementById("micBtn");
const siriContainer = document.getElementById("siri-container");

const siriWave = new SiriWave({
  container: siriContainer,
  width: 400,
  height: 120,
  style: "ios9",
  amplitude: 1,
  speed: 0.3,
  autostart: false
});

async function sendMessage(text, isVoice=false) {
  if (!text || !text.trim()) return;
  const msg = document.createElement("div");
  msg.className = "user-msg";
  msg.textContent = isVoice ? "🧑 (Voice): " + text : "🧑: " + text;
  chatLog.appendChild(msg);
  chatLog.scrollTop = chatLog.scrollHeight;

  // Typing bubble
  const typingBubble = document.createElement("div");
  typingBubble.className = "typing";
  typingBubble.innerHTML = '<div class="dot"></div><div class="dot"></div><div class="dot"></div>';
  chatLog.appendChild(typingBubble);
  chatLog.scrollTop = chatLog.scrollHeight;

  // Fake API call
  const response = await fetch("/ask", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text })
  });
  const data = await response.json();

  // Remove typing bubble
  chatLog.removeChild(typingBubble);

  const botMsg = document.createElement("div");
  botMsg.className = "bot-msg";
  botMsg.textContent = "🤖: " + data.answer;
  chatLog.appendChild(botMsg);
  chatLog.scrollTop = chatLog.scrollHeight;

  if (!isVoice) messageBox.value = "";
}

sendBtn.addEventListener("click", () => sendMessage(messageBox.value));
messageBox.addEventListener("keypress", (e) => {
  if (e.key === "Enter") sendMessage(messageBox.value);
});

// Mic recognition
let recognition;
let micOn = false;
if ("webkitSpeechRecognition" in window) {
  recognition = new webkitSpeechRecognition();
  recognition.continuous = true; recognition.interimResults = false; recognition.lang = "en-US";
  recognition.onresult = (event) => {
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (event.results[i].isFinal) {
        sendMessage(event.results[i][0].transcript.trim(), true);
      }
    }
  };
  recognition.onend = () => { if (micOn) recognition.start(); };
}
micBtn.addEventListener("click", () => {
  if (!recognition) { alert("Speech Recognition not supported"); return; }
  if (!micOn) {
    micOn = true; micBtn.classList.add("listening"); micBtn.textContent = "🎙 Listening...";
    siriContainer.classList.add("active"); siriWave.start(); recognition.start();
  } else {
    micOn = false; micBtn.classList.remove("listening"); micBtn.textContent = "🎤 Start Mic";
    siriContainer.classList.remove("active"); siriWave.stop(); recognition.stop();
  }
});
