const micBtn = document.getElementById('micBtn');
const muteBtn = document.getElementById('muteBtn');
const textForm = document.getElementById('textForm');
const textInput = document.getElementById('textInput');
const recognized = document.getElementById('recognized');
const answer = document.getElementById('answer');
const statusDot = document.getElementById('statusDot');
const statusText = document.getElementById('statusText');

// Voice out (speech synthesis)
let voiceMuted = false;
muteBtn.addEventListener('click', () => {
  voiceMuted = !voiceMuted;
  muteBtn.textContent = voiceMuted ? '🔈' : '🔇';
});
let siriWave = new SiriWave({
  container: document.getElementById("siri-container"),
  width: 500,
  height: 200,
  style: "ios9", // other option: 'ios'
  autostart: false,
  amplitude: 0,
  speed: 0.2,
});

// Waveform visualizer
const wave = document.getElementById('wave');
const wctx = wave.getContext('2d');
wctx.lineWidth = 3;

let audioCtx, analyser, dataArr, micStream, raf;
let listening = false;

async function startListening(){
  if(listening) return;
  try{
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const src = audioCtx.createMediaStreamSource(micStream);
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 1024;
    dataArr = new Uint8Array(analyser.frequencyBinCount);
    src.connect(analyser);
    listening = true;
    micBtn.classList.add('listening');
    setStatus('listening', '#42e6ff');
    animateWave();
    startRecognition();
  }catch(err){
    console.error(err);
    setStatus('microphone blocked', '#ff6262');
  }
}
function stopListening(){
  if(!listening) return;
  if (raf) cancelAnimationFrame(raf);
  if (micStream) micStream.getTracks().forEach(t=>t.stop());
  if (audioCtx) audioCtx.close();
  listening = false;
  micBtn.classList.remove('listening');
  setStatus('idle', '#888');
  stopRecognition();
  drawIdle();
}
function animateWave(){
  const { width, height } = wave;
  wctx.clearRect(0,0,width,height);
  // clip to circle
  wctx.save();
  wctx.beginPath();
  wctx.arc(width/2, height/2, Math.min(width,height)/2 - 8, 0, Math.PI*2);
  wctx.clip();

  analyser.getByteTimeDomainData(dataArr);
  // background glow
  const grad = wctx.createRadialGradient(width/2,height/2,60,width/2,height/2,220);
  grad.addColorStop(0,'rgba(79,173,255,.08)');
  grad.addColorStop(1,'rgba(0,0,0,0)');
  wctx.fillStyle = grad;
  wctx.fillRect(0,0,width,height);

  // waveform
  wctx.beginPath();
  const slice = width / dataArr.length;
  let x = 0;
  for(let i=0;i<dataArr.length;i++){
    const v = (dataArr[i] - 128)/128;
    const y = height/2 + v * (height*0.35);
    if(i===0) wctx.moveTo(x,y); else wctx.lineTo(x,y);
    x += slice;
  }
  const glow = '#8dd9ff';
  wctx.strokeStyle = glow;
  wctx.shadowColor = glow;
  wctx.shadowBlur = 18;
  wctx.stroke();

  wctx.restore();
  raf = requestAnimationFrame(animateWave);
}
function drawIdle(){
  const { width, height } = wave;
  wctx.clearRect(0,0,width,height);
  wctx.save();
  wctx.beginPath();
  wctx.arc(width/2, height/2, Math.min(width,height)/2 - 8, 0, Math.PI*2);
  wctx.clip();
  wctx.beginPath();
  wctx.moveTo(30, height/2);
  wctx.lineTo(width-30, height/2);
  wctx.strokeStyle = 'rgba(255,255,255,.15)';
  wctx.lineWidth = 2;
  wctx.stroke();
  wctx.restore();
}
drawIdle();

function setStatus(text, color){
  statusText.textContent = text;
  statusDot.style.background = color;
  statusDot.style.boxShadow = `0 0 10px ${color}`;
}

// Web Speech API (recognition)
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognizer = SpeechRecognition ? new SpeechRecognition() : null;
let recognizing = false;
if(recognizer){
  recognizer.lang = 'en-US';
  recognizer.interimResults = true;
  recognizer.continuous = true;
  recognizer.onstart = () => { recognizing = true; };
  recognizer.onerror = (e) => console.log('recognizer error', e);
  recognizer.onend = () => {
    recognizing = false;
    if(listening) recognizer.start(); // auto-restart while listening
  };
  recognizer.onresult = (event) => {
    let interim = '', final = '';
    for(let i=event.resultIndex; i<event.results.length; i++){
      const t = event.results[i][0].transcript;
      if(event.results[i].isFinal) final += t + ' ';
      else interim += t;
    }
    recognized.innerHTML = `<div class="muted">${interim}</div><div>${final}</div>`;
    if(final.trim()){
      askServer(final.trim());
    }
  };
}
function updateClock() {
    const now = new Date();
    const hours = String(now.getHours()).padStart(2, '0');
    const minutes = String(now.getMinutes()).padStart(2, '0');
    const seconds = String(now.getSeconds()).padStart(2, '0');
    document.getElementById("clock").textContent = `${hours}:${minutes}:${seconds}`;
  }
  setInterval(updateClock, 1000);
  updateClock(); // init immediately
function startRecognition(){
  if(recognizer && !recognizing) recognizer.start();
}
function stopRecognition(){
  if(recognizer && recognizing) recognizer.stop();
}
micBtn.addEventListener('click', () => {
  if(listening) stopListening(); else startListening();
});

textForm.addEventListener('submit', (e)=>{
  e.preventDefault();
  const t = textInput.value.trim();
  if(!t) return;
  recognized.innerHTML = `<div>${t}</div>`;
  textInput.value = '';
  askServer(t);
});
let socket = new WebSocket("ws://localhost:8000/ws");

socket.onmessage = (event) => {
  let data = JSON.parse(event.data);
  showReply(data.reply);
};

function sendMessage(){
  if(messageBox.value.trim()!==""){
    socket.send(messageBox.value);
    addMessage("You", messageBox.value);
    messageBox.value="";
  }
}

// helper function
function addMessage(sender, text){
  const msg = document.createElement("div");
  msg.innerHTML = `<b>${sender}:</b> ${text}`;
  document.body.appendChild(msg);
}

function showReply(text){
  const msg = document.createElement("div");
  msg.innerHTML = `<b>AI:</b> ${text}`;
  document.body.appendChild(msg);
}
function typeWriterEffect(text){
  let i=0;
  const msg = document.createElement("div");
  msg.style.color = "cyan";
  document.body.appendChild(msg);

  function typing(){
    if(i < text.length){
      msg.innerHTML += text.charAt(i);
      i++;
      setTimeout(typing, 50);
    }
  }
  typing();
}

function showReply(text){
  typeWriterEffect("AI: " + text);
}

  const messageBox = document.getElementById("messageBox");
  const sendBtn = document.getElementById("sendBtn");

  // Message send function
  async function sendMessage() {
    const text = messageBox.value.trim();
    if (!text) return;

    // Show user message
    addMessage("You", text);
    messageBox.value = "";

    // Send to Flask backend
    try {
      const response = await fetch("/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });
      const data = await response.json();
      showReply(data.answer);
    } catch (err) {
      showReply("⚠️ Error: Couldn't reach the server.");
    }
  }

  sendBtn.addEventListener("click", sendMessage);
  messageBox.addEventListener("keypress", (e) => {
    if (e.key === "Enter") sendMessage();
  });

  // Helper functions
  function addMessage(sender, text) {
    const msg = document.createElement("div");
    msg.innerHTML = `<b style="color:yellow">${sender}:</b> ${text}`;
    document.body.appendChild(msg);
  }

  function showReply(text) {
    typeWriterEffect("AXIS: " + text);
  }

  // Typewriter effect for assistant reply
  function typeWriterEffect(text) {
    let i = 0;
    const msg = document.createElement("div");
    msg.style.color = "cyan";
    document.body.appendChild(msg);

    function typing() {
      if (i < text.length) {
        msg.innerHTML += text.charAt(i);
        i++;
        setTimeout(typing, 40);
      }
    }
    typing();
  }
const messageContent = document.getElementById("messageContent");

function addMessage(sender, text){
  const msg = document.createElement("div");
  msg.innerHTML = `<b>${sender}:</b> ${text}`;
  messageContent.appendChild(msg);
  messageContent.scrollTop = messageContent.scrollHeight; // auto scroll
}

function showReply(text){
  typeWriterEffect("AXIS: " + text);
}

function typeWriterEffect(text){
  let i = 0;
  const msg = document.createElement("div");
  messageContent.appendChild(msg);

  function typing(){
    if(i < text.length){
      msg.innerHTML += text.charAt(i);
      i++;
      setTimeout(typing, 40);
      messageContent.scrollTop = messageContent.scrollHeight;
    }
  }
  typing();
}


async function askServer(text){
  setStatus('thinking…', '#a2b3ff');
  const res = await fetch('/ask',{
    method:'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({text})
  });
  const data = await res.json();
  answer.innerHTML = `<div>${data.answer}</div>`;
  setStatus(listening? 'listening':'idle', listening? '#42e6ff':'#888');
  speak(data.answer);
}

function speak(text){
  if(voiceMuted) return;
  if(!('speechSynthesis' in window)) return;
  const utter = new SpeechSynthesisUtterance(text);
  utter.rate = 1.05;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utter);
}