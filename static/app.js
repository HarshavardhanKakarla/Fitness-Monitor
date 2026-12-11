const state = {
  sourceMode: "webcam",
  uploadId: null,
  ws: null,
  mediaStream: null,
  captureVideo: null,
  captureCanvas: null,
  inFlight: false,
  running: false,
  lastSummary: null,
  trendChart: null,
  breakdownChart: null,
};

const el = (id) => document.getElementById(id);

function showToast(msg) {
  const toast = el("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toast.classList.add("hidden"), 3200);
}

// Tab switching
document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    el(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "analytics") {
      loadAnalytics();
    }
  });
});

// Input source toggle
document.querySelectorAll(".seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (state.running) return;
    document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.sourceMode = btn.dataset.source;
    el("upload-wrap").classList.toggle("hidden", state.sourceMode !== "upload");
  });
});

// Video upload
el("video-file").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  el("upload-label").textContent = "Uploading...";
  const res = await fetch("/api/session/upload", { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json();
    showToast(err.detail || "Upload failed");
    el("upload-label").textContent = "Choose Video (.mp4 / .mov)";
    return;
  }
  const data = await res.json();
  state.uploadId = data.upload_id;
  el("upload-label").textContent = file.name;
  showToast(`Uploaded ${file.name}`);
});

// Session controls
el("btn-start").addEventListener("click", async () => {
  const targetReps = parseInt(el("target-reps").value || "0", 10);
  if (state.sourceMode === "upload") {
    if (!state.uploadId) {
      showToast("Please upload a video file first.");
      return;
    }
    startUploadStream(state.uploadId, targetReps);
  } else {
    await startWebcamStream(targetReps);
  }
});

el("btn-stop").addEventListener("click", () => {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.send("stop");
  }
  stopLocalMedia();
});

el("btn-reset").addEventListener("click", () => {
  cleanupSessionUI();
  showToast("Session reset.");
});

el("btn-save").addEventListener("click", async () => {
  if (!state.lastSummary) return;
  const res = await fetch("/api/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      duration: state.lastSummary.elapsed || 1,
      reps: state.lastSummary.reps || { squat: 0, pushup: 0, pullup: 0 },
      form_score: state.lastSummary.form_score ?? 100,
      dominant_exercise: state.lastSummary.dominant_exercise || "mixed",
    }),
  });
  if (res.ok) {
    showToast("Session saved to database.");
    cleanupSessionUI();
  } else {
    showToast("Failed to save session.");
  }
});

el("btn-discard").addEventListener("click", () => {
  cleanupSessionUI();
  showToast("Session discarded.");
});

el("btn-clean-empty").addEventListener("click", async () => {
  const res = await fetch("/api/sessions/empty", { method: "DELETE" });
  const data = await res.json();
  showToast(`Removed ${data.removed} empty session(s).`);
  loadAnalytics();
});

async function startWebcamStream(targetReps) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showToast("Browser camera API unavailable. Use HTTPS or localhost.");
    return;
  }

  try {
    state.mediaStream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
      audio: false,
    });
  } catch (err) {
    showToast("Camera permission denied or no webcam detected.");
    return;
  }

  const video = document.createElement("video");
  video.srcObject = state.mediaStream;
  video.muted = true;
  video.playsInline = true;
  await video.play();

  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 480;

  state.captureVideo = video;
  state.captureCanvas = canvas;
  state.running = true;
  state.lastSummary = null;
  setActiveStreamUI(true);

  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/stream?target_reps=${targetReps}`);
  state.ws = ws;

  ws.onopen = () => {
    state.inFlight = false;
    sendNextWebcamFrame();
  };

  ws.onmessage = (event) => {
    state.inFlight = false;
    const data = JSON.parse(event.data);
    applyTelemetry(data);
    if (data.running && state.running) {
      requestAnimationFrame(sendNextWebcamFrame);
    } else if (data.session_done) {
      stopLocalMedia();
    }
  };

  ws.onerror = () => {
    showToast("WebSocket connection error.");
    stopLocalMedia();
    setActiveStreamUI(false);
  };

  ws.onclose = () => {
    stopLocalMedia();
    state.running = false;
    setActiveStreamUI(false);
  };
}

function sendNextWebcamFrame() {
  if (!state.running || state.inFlight || !state.ws || state.ws.readyState !== WebSocket.OPEN) {
    return;
  }
  const ctx = state.captureCanvas.getContext("2d");
  ctx.drawImage(state.captureVideo, 0, 0, 640, 480);
  state.inFlight = true;
  state.captureCanvas.toBlob(
    (blob) => {
      if (blob && state.ws && state.ws.readyState === WebSocket.OPEN) {
        state.ws.send(blob);
      } else {
        state.inFlight = false;
      }
    },
    "image/jpeg",
    0.72
  );
}

function startUploadStream(uploadId, targetReps) {
  state.running = true;
  state.lastSummary = null;
  setActiveStreamUI(true);

  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/upload/${uploadId}?target_reps=${targetReps}`);
  state.ws = ws;

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.type === "error") {
      showToast(data.detail || "Upload playback failed.");
      setActiveStreamUI(false);
      state.running = false;
      return;
    }
    applyTelemetry(data);
    if (data.session_done) {
      state.running = false;
      state.uploadId = null;
      el("upload-label").textContent = "Choose Video (.mp4 / .mov)";
      setActiveStreamUI(false);
    }
  };

  ws.onclose = () => {
    state.running = false;
    setActiveStreamUI(false);
  };
}

function stopLocalMedia() {
  state.running = false;
  state.inFlight = false;
  if (state.mediaStream) {
    state.mediaStream.getTracks().forEach((t) => t.stop());
    state.mediaStream = null;
  }
  state.captureVideo = null;
  state.captureCanvas = null;
}

function setActiveStreamUI(isLive) {
  const pill = el("status-pill");
  pill.className = `status-pill ${isLive ? "pill-live" : "pill-idle"}`;
  el("status-text").textContent = isLive ? "Live Tracking" : "Standby";

  el("btn-start").classList.toggle("hidden", isLive);
  el("btn-stop").classList.toggle("hidden", !isLive);

  el("video-stream").classList.toggle("hidden", !isLive);
  el("video-placeholder").classList.toggle("hidden", isLive);
  if (isLive) {
    el("summary-panel").classList.add("hidden");
  }
}

function cleanupSessionUI() {
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.close();
  }
  stopLocalMedia();
  state.lastSummary = null;
  setActiveStreamUI(false);
  el("video-stream").removeAttribute("src");
  applyTelemetry({
    running: false,
    session_done: false,
    exercise: "idle",
    confidence: 0,
    reps: { squat: 0, pushup: 0, pullup: 0 },
    total_reps: 0,
    feedback: "Ready — position yourself in frame",
    quality: "neutral",
    elapsed: 0,
    form_score: 100,
    target_reps: Number(el("target-reps").value || 20),
  });
}

function applyTelemetry(data) {
  if (data.frame) {
    el("video-stream").src = `data:image/jpeg;base64,${data.frame}`;
  }

  const ex = data.exercise || "idle";
  const confPct = Math.round((data.confidence || 0) * 100);
  el("detected-exercise").textContent = ex.toUpperCase();
  el("confidence-pct").textContent = `${confPct}%`;
  el("confidence-bar").style.width = `${Math.min(Math.max(confPct, 0), 100)}%`;

  const reps = data.reps || { squat: 0, pushup: 0, pullup: 0 };
  ["squat", "pushup", "pullup"].forEach((k) => {
    el(`rep-${k}`).textContent = reps[k] || 0;
    el(`tile-${k}`).classList.toggle("active", ex === k);
  });

  const cueBanner = el("cue-banner");
  const q = data.quality || "neutral";
  cueBanner.className = `cue-banner cue-${q === "bad" ? "bad" : q === "good" ? "good" : "neutral"}`;
  el("cue-text").textContent = data.feedback || "Ready — position yourself in frame";

  el("elapsed-time").textContent = `${data.elapsed || 0}s`;
  el("form-score").textContent = `${Math.round(data.form_score ?? 100)}%`;

  const target = Number(data.target_reps ?? el("target-reps").value ?? 0);
  const total = data.total_reps || 0;
  el("goal-card").classList.toggle("hidden", target <= 0);
  if (target > 0) {
    el("goal-text").textContent = `${total} / ${target} reps`;
    el("goal-bar").style.width = `${Math.min((total / target) * 100, 100)}%`;
  }

  if (data.session_done && !data.running) {
    state.lastSummary = data;
    setActiveStreamUI(false);
    el("summary-panel").classList.remove("hidden");
    el("sum-duration").textContent = `${data.elapsed || 0}s`;
    el("sum-reps").textContent = String(total);
    el("sum-score").textContent = `${(data.form_score ?? 100).toFixed(1)}%`;
    el("sum-dominant").textContent = (data.dominant_exercise || "mixed").toUpperCase();
  }
}

async function loadAnalytics() {
  const res = await fetch("/api/sessions");
  const { stats, sessions } = await res.json();

  el("ana-sessions").textContent = stats.total_sessions;
  el("ana-reps").textContent = stats.total_reps;
  el("ana-duration").textContent = `${stats.avg_duration}s`;
  el("ana-score").textContent = `${stats.avg_form_score}%`;

  const emptyCount = sessions.filter((s) => s.squat + s.pushup + s.pullup === 0).length;
  const cleanBtn = el("btn-clean-empty");
  cleanBtn.classList.toggle("hidden", emptyCount === 0);
  cleanBtn.textContent = `Clean ${emptyCount} Empty Row(s)`;

  const tbody = el("history-tbody");
  tbody.innerHTML = "";
  [...sessions].reverse().forEach((s) => {
    const total = s.squat + s.pushup + s.pullup;
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${s.time}</td>
      <td>${s.duration}s</td>
      <td>${s.squat}</td>
      <td>${s.pushup}</td>
      <td>${s.pullup}</td>
      <td><strong>${total}</strong></td>
      <td>${Number(s.form_score).toFixed(1)}%</td>
      <td>${String(s.dominant_exercise || "mixed").toUpperCase()}</td>
    `;
    tbody.appendChild(tr);
  });

  renderCharts(sessions);
}

function renderCharts(sessions) {
  const labels = sessions.map((s) => s.time);
  const squats = sessions.map((s) => s.squat);
  const pushups = sessions.map((s) => s.pushup);
  const pullups = sessions.map((s) => s.pullup);

  if (state.trendChart) state.trendChart.destroy();
  state.trendChart = new Chart(el("trend-chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Squats", data: squats, borderColor: "#10B981", backgroundColor: "rgba(16,185,129,0.16)", tension: 0.35, fill: true },
        { label: "Pushups", data: pushups, borderColor: "#06B6D4", backgroundColor: "rgba(6,182,212,0.12)", tension: 0.35, fill: true },
        { label: "Pullups", data: pullups, borderColor: "#F59E0B", backgroundColor: "rgba(245,158,11,0.12)", tension: 0.35, fill: true },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#CBD5E1" } } },
      scales: {
        x: { ticks: { color: "#94A3B8" }, grid: { color: "#1E293B" } },
        y: { ticks: { color: "#94A3B8" }, grid: { color: "#1E293B" }, beginAtZero: true },
      },
    },
  });

  const totals = [
    squats.reduce((a, b) => a + b, 0),
    pushups.reduce((a, b) => a + b, 0),
    pullups.reduce((a, b) => a + b, 0),
  ];

  if (state.breakdownChart) state.breakdownChart.destroy();
  state.breakdownChart = new Chart(el("breakdown-chart"), {
    type: "bar",
    data: {
      labels: ["Squat", "Pushup", "Pullup"],
      datasets: [
        {
          label: "Total Reps",
          data: totals,
          backgroundColor: ["#10B981", "#06B6D4", "#F59E0B"],
          borderRadius: 8,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#94A3B8" }, grid: { display: false } },
        y: { ticks: { color: "#94A3B8" }, grid: { color: "#1E293B" }, beginAtZero: true },
      },
    },
  });
}
