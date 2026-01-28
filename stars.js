const canvas = document.getElementById("stars");
const ctx = canvas.getContext("2d");

let w, h;
let particles = [];   // 3D sphere particles
let stars = [];       // falling stars

const numParticles = 2000;
const numStars = 300;

let angleX = 0.002;
let angleY = 0.003;

function resize() {
  w = canvas.width = window.innerWidth;
  h = canvas.height = window.innerHeight;
}
resize();
window.addEventListener("resize", resize);

// 🌌 Create sphere particles
for (let i = 0; i < numParticles; i++) {
  const theta = Math.random() * Math.PI * 2;
  const phi = Math.acos((Math.random() * 2) - 1);
  const radius = Math.min(w, h) / 3;

  particles.push({
    x: radius * Math.sin(phi) * Math.cos(theta),
    y: radius * Math.sin(phi) * Math.sin(theta),
    z: radius * Math.cos(phi)
  });
}

// 🌠 Create falling stars
function createStars() {
  stars = [];
  for (let i = 0; i < numStars; i++) {
    stars.push({
      x: Math.random() * w,
      y: Math.random() * h,
      size: Math.random() * 2,
      speed: Math.random() * 0.5 + 0.2
    });
  }
}
createStars();

function rotateX(p, angle) {
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  const y = p.y * cos - p.z * sin;
  const z = p.y * sin + p.z * cos;
  return {x: p.x, y, z};
}

function rotateY(p, angle) {
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  const x = p.z * sin + p.x * cos;
  const z = p.z * cos - p.x * sin;
  return {x, y: p.y, z};
}

function project(p) {
  const scale = 600 / (600 + p.z);
  return {
    x: p.x * scale + w / 2,
    y: p.y * scale + h / 2,
    size: scale
  };
}

function animate() {
  ctx.fillStyle = "black";
  ctx.fillRect(0, 0, w, h);

  // ✨ Falling stars
  ctx.fillStyle = "white";
  for (let i = 0; i < stars.length; i++) {
    const s = stars[i];
    ctx.beginPath();
    ctx.arc(s.x, s.y, s.size, 0, Math.PI * 2);
    ctx.fill();

    s.y += s.speed;
    if (s.y > h) {
      s.y = 0;
      s.x = Math.random() * w;
    }
  }

  // 🌌 Sphere stars
  for (let i = 0; i < particles.length; i++) {
    let p = particles[i];
    p = rotateX(p, angleX);
    p = rotateY(p, angleY);
    particles[i] = p;

    const proj = project(p);

    ctx.beginPath();
    ctx.arc(proj.x, proj.y, proj.size * 1.2, 0, Math.PI * 2);
    ctx.fillStyle = "white";
    ctx.fill();
  }

  requestAnimationFrame(animate);
}

animate();
