const $ = selector => document.querySelector(selector);
let apiBase = window.location.hostname.endsWith(".github.io") || window.location.protocol === "file:"
  ? ""
  : window.location.origin;
let socket;
let voiceGender = "female";
let ledOn = false;
let fanOn = false;
let mediaRecorder;
let audioStream;
let audioContext;
let analyser;
let animationFrame;
let holdToTalkActive = false;
const routeNames = new Set(["home", "devices", "connect", "flasher", "secrets"]);
const dashboardId = sessionStorage.getItem("dashboard-id") || crypto.randomUUID();
sessionStorage.setItem("dashboard-id", dashboardId);

async function api(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, { credentials: "include", ...options });
  if (!response.ok) {
    if (response.status === 401 && path !== "/api/auth/login" && path !== "/api/auth/me") {
      setAuthenticated(false);
    }
    let message = response.statusText;
    try { message = (await response.json()).detail || message; } catch {}
    throw new Error(message);
  }
  return response.headers.get("content-type")?.includes("application/json")
    ? response.json()
    : response;
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

function setAuthenticated(authenticated) {
  $("#loginScreen").hidden = authenticated;
  $("#app").hidden = !authenticated;
}

function currentRoute() {
  const route = window.location.pathname.replace(/^\/+|\/+$/g, "");
  if (!route) return "root";
  return routeNames.has(route) ? route : "home";
}

function applyRoute(route = currentRoute()) {
  document.querySelectorAll("[data-dashboard-view]").forEach(section => {
    section.hidden = route !== "root" && section.dataset.dashboardView !== route;
  });
  document.querySelectorAll("[data-route-link]").forEach(link => {
    const active = link.dataset.routeLink === route;
    link.setAttribute("aria-current", active ? "page" : "false");
  });
  const title = route === "root" ? "Console" : `${route[0].toUpperCase()}${route.slice(1)}`;
  document.title = `${title} // ${$("#brandTitle").textContent || "Assistant"}`;
}

async function navigateRoute(event) {
  event.preventDefault();
  const route = event.currentTarget.dataset.routeLink;
  history.pushState({}, "", `/${route}`);
  applyRoute(route);
  if (route === "connect" || route === "secrets") await loadConfigurationStatus();
}

async function checkSession() {
  if (!apiBase) apiBase = $("#apiBase").value.trim().replace(/\/$/, "");
  const session = await api("/api/auth/me");
  if (session.authenticated) {
    $("#apiBase").value = apiBase;
    setAuthenticated(true);
    await connect();
  }
}

async function connect() {
  const [capabilities, tools, status, voice] = await Promise.all([
    api("/api/capabilities"), api("/api/tools"), api("/api/status"), api("/api/voice"),
  ]);
  const device = capabilities.esp32;
  const badge = device.hardware_state;
  document.title = capabilities.dashboard_title;
  $("#brandTitle").textContent = capabilities.dashboard_title;
  $("#assistantBrand").textContent = capabilities.assistant_name;
  $("#identity").innerHTML = `<b>${escapeHtml(capabilities.assistant_name)}</b>
    <p>Persona: ${escapeHtml(capabilities.agent_persona_name)}</p>
    <p>Built by ${escapeHtml(capabilities.creator_name)}<br>${escapeHtml(capabilities.creator_details)}</p>
    <p>${escapeHtml(capabilities.project_description)}</p>
    <p><span class="badge ${device.connected ? "" : "offline"}">${badge}</span></p>
    <p>Browser microphone and speaker: ${device.browser_audio_available ? "available" : "unavailable"}<br>
    Hardware: ${escapeHtml((device.connected ? device.active_hardware_tools : device.simulated_hardware_tools).join(", ") || "not connected")}<br>
    Last heartbeat: ${escapeHtml(device.last_heartbeat || "none")}</p>
    <b>Allowed capabilities</b><ul>${capabilities.allowed_capabilities.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    ${capabilities.inactive_capabilities.length ? `<p class="muted">Inactive: ${capabilities.inactive_capabilities.map(escapeHtml).join(", ")}</p>` : ""}`;
  $("#brain").textContent = `Engine: ${capabilities.brain_mode} | Agent Zero: ${capabilities.integrations.agent_zero_configured ? "configured" : "off"}`;
  $("#connection").textContent = `ADMIN SESSION // ESP32 ${device.connected ? "ONLINE" : "SIMULATION"}`;
  $("#language").value = voice.language;
  voiceGender = voice.gender;
  $(`.voice-pill[data-gender="${voiceGender}"]`).classList.add("primary");
  $("#voiceInfo").textContent = `Voice: ${voice.language}, ${voice.gender}`;
  $("#toolList").replaceChildren(...tools.tools.map(tool => {
    const button = document.createElement("button");
    button.textContent = tool.name;
    button.title = tool.description;
    button.addEventListener("click", async () => {
      if (tool.name === "set_led") return invokeTool(tool.name, { on: !ledOn, brightness: Number($("#ledBrightness").value) });
      if (tool.name === "set_fan") return invokeTool(tool.name, { on: !fanOn, speed: Number($("#fanSpeed").value) });
      if (tool.name === "set_tts_language") return invokeTool(tool.name, { language: $("#language").value, gender: voiceGender });
      if (tool.name === "control_device") {
        const name = window.prompt("Enter the exact device name shown in the device list:");
        if (!name) return;
        const action = window.prompt("Action: open, close, angle, on, off, or set:");
        if (!action) return;
        const arguments_ = { name, action };
        if (action === "angle") arguments_.angle = Number(window.prompt("Servo angle (0–180):", "90"));
        if (action === "set") arguments_.value = Number(window.prompt("PWM value (0–255):", "128"));
        return invokeTool(tool.name, arguments_);
      }
      return invokeTool(tool.name, {});
    });
    return button;
  }));
  if (status.active_task) showTask(status.active_task);
  updateHardware(status.device_status || {});
  renderSpeaking(status.speaking);
  await Promise.all([loadDevices(), loadApprovals()]);
  await loadConfigurationStatus();
  applyRoute();
  openEventSocket();
  await refreshStatus();
  await updateDashboardPresence(true);
}

function statusCard(label, state, detail) {
  const card = document.createElement("section");
  card.innerHTML = `<b>${escapeHtml(label)}</b><p class="badge ${state ? "" : "offline"}">${state ? "CONFIGURED / AVAILABLE" : "UNAVAILABLE / UNCONFIGURED"}</p><p class="muted">${escapeHtml(detail)}</p>`;
  return card;
}

async function loadConfigurationStatus() {
  try {
    const [configuration, agentHealth, homeHealth] = await Promise.all([
      api("/api/configuration/status"),
      api("/api/agent-zero/health"),
      api("/api/home-assistant/health"),
    ]);
    const connectionRoot = $("#connectionStatus");
    if (connectionRoot) {
      connectionRoot.replaceChildren(
        statusCard("Agent Zero", agentHealth.available, agentHealth.available ? "Health check succeeded." : "Configure and start Agent Zero."),
        statusCard("Home Assistant", homeHealth.available, homeHealth.available ? "Health check succeeded." : "Configure and start Home Assistant."),
        statusCard("ESP32", configuration.esp32.base_url_configured && configuration.esp32.api_key_configured, configuration.esp32.simulation ? "Simulation mode is enabled." : "Waiting for device heartbeat."),
        statusCard("Voice services", configuration.voice.whisper_url_configured && configuration.voice.kokoro_url_configured, "Backend-owned STT/TTS endpoints; live model readiness is reported by the services."),
      );
      $("#connectionGuidance").textContent = configuration.agent_zero.configured && configuration.home_assistant.configured
        ? "Both integrations are configured; availability is determined by their health checks."
        : "One or more integrations are not configured. No credentials are shown in this page.";
    }
    const secretRoot = $("#secretStatus");
    if (secretRoot) {
      const entries = [
        ["Admin authentication", configuration.admin_authentication],
        ["Agent Zero API key", configuration.agent_zero.api_key_configured],
        ["Home Assistant token", configuration.home_assistant.token_configured],
        ["ESP32 API key", configuration.esp32.api_key_configured],
      ];
      secretRoot.replaceChildren(...entries.map(([label, configured]) => statusCard(label, configured, configured ? "Configured; value hidden." : "Missing from local environment.")));
    }
  } catch (error) {
    $("#connectionStatus")?.replaceChildren(statusCard("Configuration status", false, error.message));
    if ($("#secretStatus")) $("#secretStatus").textContent = `Configuration status unavailable: ${error.message}`;
  }
}

function openEventSocket() {
  if (socket) socket.close();
  const socketUrl = new URL("/ws/events", apiBase || window.location.origin);
  socketUrl.protocol = socketUrl.protocol === "https:" ? "wss:" : "ws:";
  socket = new WebSocket(socketUrl);
  socket.onmessage = ({ data }) => {
    const event = JSON.parse(data);
    appendEvent(event);
    if (event.type === "snapshot" && event.task) showTask(event.task);
    if (event.type === "agent_zero_task") showTask(event.task, event.timestamp);
    if (event.type === "agent_zero_task") showTask(event.task, event.timestamp);
    if (event.type === "device_status") updateHardware(event.status || {});
    if (event.type === "speaking_state") renderSpeaking(event);
    if (event.type.startsWith("approval_")) loadApprovals().catch(showError);
  };
  socket.onclose = event => {
    if (event.code === 4401) {
      setAuthenticated(false);
      $("#loginError").textContent = "Your admin session expired. Please sign in again.";
    }
  };
}

function appendEvent(event) {
  const log = $("#eventLog");
  log.textContent = `[${event.timestamp || new Date().toISOString()}] ${event.type}: ${JSON.stringify(event)}\n${log.textContent}`.slice(0, 10000);
}

function showTask(task, timestamp) {
  const time = timestamp || task.timestamp || "—";
  const sources = Array.isArray(task.source_urls) && task.source_urls.length
    ? `\nSOURCES:\n${task.source_urls.join("\n")}\n`
    : "";
  const artifacts = Array.isArray(task.artifacts) && task.artifacts.length
    ? `\nARTIFACTS:\n${task.artifacts.map(item => item.url || item.path || item.name || JSON.stringify(item)).join("\n")}\n`
    : "";
  $("#task").textContent = `TASK: ${task.current_task || task.task || task.name || "Active"}\nSTATUS: ${task.status || "active"}\nSTEP: ${task.current_step || task.step || "—"}\nTIME: ${time}${sources}${artifacts}\n${JSON.stringify(task, null, 2)}`;
}

function renderSpeaking(state = {}) {
  const active = Boolean(
    state.is_speaking && document.visibilityState === "visible" && !$("#app").hidden
  );
  const ring = $("#jarvisRing");
  ring.classList.toggle("active", active);
  ring.style.setProperty("--energy", Math.max(0, Math.min(1, Number(state.energy) || 0)));
  $("#speakingState").textContent = active
    ? `SPEAKING // ${state.source || "TTS"} // ${state.language || ""} ${state.voice_gender || ""}`
    : "VOICE STANDBY";
}

async function updateDashboardPresence(visible = document.visibilityState === "visible") {
  if ($("#app").hidden) return;
  try {
    const state = await api("/api/dashboard/presence", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dashboard_id: dashboardId, visible }),
    });
    renderSpeaking(state.speaking);
  } catch (error) {
    if (visible) $("#speakingState").textContent = `PRESENCE ERROR: ${error.message}`;
  }
}

async function sendSpeakingState(isSpeaking, energy = 0) {
  if (document.visibilityState !== "visible" || $("#app").hidden) return;
  try {
    const state = await api("/api/dashboard/speaking", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dashboard_id: dashboardId,
        is_speaking: isSpeaking,
        energy,
        language: $("#language").value,
        voice_gender: voiceGender,
      }),
    });
    renderSpeaking(state);
  } catch (error) {
    $("#speakingState").textContent = `SPEAKING STATE ERROR: ${error.message}`;
  }
}

function updateHardware(status) {
  const distance = Number(status.distance_cm);
  if (Number.isFinite(distance) && distance >= 0) {
    $("#distance").textContent = `${distance.toFixed(1)} cm`;
    $("#distanceGauge").style.setProperty("--gauge", `${Math.max(3, Math.min(100, (100 - distance) * 1.4))}%`);
  }
  if (typeof status.led_on === "boolean") {
    ledOn = status.led_on;
    $("#ledToggle").textContent = `LED: ${ledOn ? "ON" : "OFF"}`;
  }
  if (typeof status.fan_on === "boolean") {
    fanOn = status.fan_on;
    $("#fanToggle").textContent = `Fan: ${fanOn ? "ON" : "OFF"}`;
  }
  if (Number.isFinite(Number(status.fan_speed))) {
    const speed = Number(status.fan_speed);
    $("#fanSpeed").value = speed;
    $("#fanSpeedValue").textContent = speed;
    $("#fanIcon").classList.toggle("spinning", fanOn && Number.isFinite(speed) && speed > 0);
  }
  $("#hardwareStatus").textContent = JSON.stringify(status, null, 2);
}

async function refreshStatus() {
  try {
    const status = await api("/api/status");
    updateHardware(status.device_status || {});
    await loadDevices();
  } catch (error) {
    $("#hardwareStatus").textContent = error.message;
  }
}

async function loadDevices() {
  const response = await api("/api/devices");
  const root = $("#deviceList");
  const devices = response.devices || [];
  root.replaceChildren(...devices.map(device => {
    const card = document.createElement("section");
    const title = document.createElement("b");
    title.textContent = `${device.name} // ${device.type}`;
    const pin = document.createElement("p");
    pin.className = "status";
    pin.textContent = device.pin_display || (
      device.channel !== undefined
        ? `CH${device.channel} / I2C GPIO 21/22`
        : `GPIO ${device.gpio_pin ?? "—"}`
    );
    const state = document.createElement("p");
    state.className = "muted";
    state.textContent = `Hardware: ${device.present ? "PRESENT" : "SIMULATION / OFFLINE"}${
      device.current_angle !== undefined ? ` | Angle: ${device.current_angle}°` : ""
    }`;
    card.append(title, pin, state);
    if (device.type === "servo" || device.type === "door_servo") {
      for (const action of ["open", "close"]) {
        const button = document.createElement("button");
        button.textContent = action.toUpperCase();
        button.addEventListener("click", () => controlNamedDevice(device.name, action));
        card.append(button);
      }
    } else if (["led_pwm", "relay_switch", "dc_motor_pwm"].includes(device.type)) {
      const row = document.createElement("div");
      row.className = "row";
      const slider = document.createElement("input");
      slider.type = "range";
      slider.min = "0";
      slider.max = "255";
      slider.value = String(device.value ?? 0);
      const label = document.createElement("span");
      label.className = "status";
      label.textContent = slider.value;
      slider.addEventListener("input", () => { label.textContent = slider.value; });
      const apply = document.createElement("button");
      apply.textContent = "Apply PWM";
      apply.addEventListener("click", () => controlNamedDevice(device.name, "set", Number(slider.value)));
      row.append(slider, label, apply);
      card.append(row);
    }
    return card;
  }));
  await loadHomeAssistantEntities();
}

async function loadHomeAssistantEntities() {
  const root = $("#homeAssistantDevices");
  try {
    const response = await api("/api/home-assistant/entities");
    const entities = response.entities || [];
    root.replaceChildren(...entities.map(entity => {
      const card = document.createElement("section");
      const title = document.createElement("b");
      title.textContent = entity.friendly_name || entity.entity_id;
      const details = document.createElement("p");
      details.className = "status";
      details.textContent = `${entity.entity_id} // ${entity.domain} // ${entity.state} // ${
        entity.available ? "AVAILABLE" : "UNAVAILABLE"
      }`;
      const updated = document.createElement("p");
      updated.className = "muted";
      updated.textContent = `Updated: ${entity.last_updated || "unknown"}`;
      card.append(title, details, updated);
      if (["light", "switch", "fan", "input_boolean"].includes(entity.domain)) {
        for (const service of ["turn_on", "turn_off"]) {
          const button = document.createElement("button");
          button.textContent = service.replace("turn_", "").toUpperCase();
          button.addEventListener("click", () => controlHomeAssistant(entity.entity_id, service));
          card.append(button);
        }
      }
      return card;
    }));
  } catch (error) {
    root.textContent = `Home Assistant unavailable: ${error.message}`;
  }
}

async function controlHomeAssistant(entityId, service) {
  try {
    const result = await api("/api/home-assistant/control", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ entity_id: entityId, service }),
    });
    $("#toolResult").textContent = JSON.stringify(result, null, 2);
    await loadHomeAssistantEntities();
  } catch (error) { showError(error); }
}

async function controlNamedDevice(name, action, value) {
  try {
    const result = await api("/api/devices/control", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, action, ...(value === undefined ? {} : { value }) }),
    });
    $("#toolResult").textContent = JSON.stringify(result, null, 2);
    await Promise.all([loadDevices(), loadApprovals()]);
  } catch (error) { showError(error); }
}

async function reattachDevices() {
  $("#probeStatus").textContent = "RE-PROBING…";
  try {
    const result = await api("/api/devices/reattach", { method: "POST" });
    $("#probeStatus").textContent = `ULTRASONIC ${result.ultrasonic_present ? "ONLINE" : "OFFLINE"} // PCA9685 ${result.pca9685_present ? "ONLINE" : "OFFLINE"}`;
    await loadDevices();
  } catch (error) {
    $("#probeStatus").textContent = `RE-PROBE FAILED: ${error.message}`;
  }
}

async function loadApprovals() {
  const { approvals } = await api("/api/approvals/pending");
  if (!approvals.length) {
    $("#approvalList").textContent = "No pending approvals.";
    return;
  }
  $("#approvalList").replaceChildren(...approvals.map(approval => {
    const card = document.createElement("article");
    card.className = "approval";
    const command = document.createElement("code");
    command.textContent = approval.command;
    const details = document.createElement("p");
    details.textContent = `Task ${approval.task_id} | Risk ${approval.risk_level} | Status ${approval.status} | Context: ${approval.working_context || "Not provided"}`;
    card.append(command, details);
    for (const decision of ["approve", "reject"]) {
      const button = document.createElement("button");
      button.textContent = decision.toUpperCase();
      if (decision === "reject") button.classList.add("danger");
      button.addEventListener("click", () => resolveApproval(approval.approval_id, decision));
      card.append(button);
    }
    return card;
  }));
}

async function resolveApproval(id, decision) {
  try {
    const result = await api(`/api/approvals/${encodeURIComponent(id)}/resolve`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    });
    appendEvent({ type: "approval_resolved", approval: result.approval });
    await Promise.all([loadApprovals(), refreshStatus()]);
  } catch (error) { showError(error); }
}

function showError(error) {
  $("#toolResult").textContent = error.message || String(error);
}

async function invokeTool(name, arguments_) {
  try {
    const result = await api(`/api/tools/${encodeURIComponent(name)}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ arguments: arguments_ }),
    });
    $("#toolResult").textContent = JSON.stringify(result, null, 2);
    if (result.status === "pending_approval") appendEvent({ type: "approval_requested", approval: result });
    await Promise.all([loadApprovals(), refreshStatus()]);
  } catch (error) { showError(error); }
}

async function sendCommand(text = $("#command").value.trim()) {
  if (!text) return;
  $("#chatLog").insertAdjacentHTML("beforeend", `<p><b>You:</b> ${escapeHtml(text)}</p>`);
  $("#command").value = "";
  try {
    const result = await api("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    $("#chatLog").insertAdjacentHTML("beforeend", `<p><b>Assistant:</b> ${escapeHtml(result.reply)}</p>`);
    $("#chatLog").scrollTop = $("#chatLog").scrollHeight;
    if (result.task) showTask(result.task);
    await Promise.all([loadApprovals(), refreshStatus()]);
    try {
      const audio = await api("/api/audio/tts", {
        method: "POST", headers: {
          "Content-Type": "application/json",
          "X-Dashboard-ID": dashboardId,
        },
        body: JSON.stringify({ message: result.reply }),
      });
      const selectedVoice = audio.headers.get("X-Voice-Id");
      const usedFallback = audio.headers.get("X-Voice-Fallback") === "true";
      $("#voiceInfo").textContent = `Voice: ${$("#language").value}, ${voiceGender}${
        usedFallback ? ` | fallback voice ${selectedVoice || "used"}` : ""
      }`;
      const player = $("#audioReply");
      if (player.dataset.objectUrl) URL.revokeObjectURL(player.dataset.objectUrl);
      player.dataset.objectUrl = URL.createObjectURL(await audio.blob());
      player.src = player.dataset.objectUrl;
      player.onplay = () => sendSpeakingState(true, 0.65);
      player.onended = () => sendSpeakingState(false);
      player.onpause = () => { if (!player.ended) sendSpeakingState(false); };
      await player.play().catch(() => {});
    } catch (error) { $("#voiceInfo").textContent = `Speech synthesis failed: ${error.message}`; }
  } catch (error) {
    $("#chatLog").insertAdjacentHTML("beforeend", `<p role="alert"><b>Error:</b> ${escapeHtml(error.message)}</p>`);
  }
}

async function startMicrophone(holdToTalk = false) {
  if (mediaRecorder?.state === "recording") return;
  audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  audioContext = new AudioContext();
  analyser = audioContext.createAnalyser();
  analyser.fftSize = 1024;
  audioContext.createMediaStreamSource(audioStream).connect(analyser);
  drawWaveform();
  const mimeType = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus"].find(type => MediaRecorder.isTypeSupported(type));
  mediaRecorder = new MediaRecorder(audioStream, mimeType ? { mimeType } : undefined);
  const chunks = [];
  mediaRecorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
  mediaRecorder.onstop = async () => {
    const blob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
    $("#micStatus").textContent = "TRANSCRIBING…";
    $("#transcript").textContent = "Audio captured; sending to Faster-Whisper…";
    try {
      const result = await api("/api/audio/stt/raw", {
        method: "POST", headers: { "Content-Type": blob.type }, body: blob,
      });
      $("#transcript").textContent = result.text || "No speech detected.";
      if (result.text) await sendCommand(result.text);
    } catch (error) { $("#transcript").textContent = `Transcription failed: ${error.message}`; }
    $("#micStatus").textContent = "MIC STANDBY";
    stopMicrophone();
  };
  mediaRecorder.start();
  $("#micStatus").textContent = "RECORDING";
  if (holdToTalk && !holdToTalkActive) stopRecording();
}

function stopRecording() {
  if (mediaRecorder?.state === "recording") mediaRecorder.stop();
}

function stopMicrophone() {
  if (animationFrame) cancelAnimationFrame(animationFrame);
  audioStream?.getTracks().forEach(track => track.stop());
  if (audioContext && audioContext.state !== "closed") audioContext.close();
  audioStream = undefined;
  audioContext = undefined;
}

function drawWaveform() {
  const canvas = $("#waveform");
  const context = canvas.getContext("2d");
  const samples = new Uint8Array(analyser.frequencyBinCount);
  const draw = () => {
    animationFrame = requestAnimationFrame(draw);
    analyser.getByteTimeDomainData(samples);
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.strokeStyle = "#00F5D4";
    context.shadowColor = "#00F5D4";
    context.shadowBlur = 12;
    context.lineWidth = 2;
    context.beginPath();
    samples.forEach((value, index) => {
      const x = index * canvas.width / samples.length;
      const y = value / 255 * canvas.height;
      if (index === 0) context.moveTo(x, y); else context.lineTo(x, y);
    });
    context.stroke();
  };
  draw();
}

$("#loginForm").addEventListener("submit", async event => {
  event.preventDefault();
  apiBase = $("#apiBase").value.trim().replace(/\/$/, "");
  $("#loginError").textContent = "";
  try {
    await api("/api/auth/login", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: $("#username").value, password: $("#password").value }),
    });
    $("#password").value = "";
    setAuthenticated(true);
    await connect();
  } catch (error) { $("#loginError").textContent = error.message; }
});
$("#logout").addEventListener("click", async () => {
  await updateDashboardPresence(false);
  await api("/api/auth/logout", { method: "POST" }).catch(() => {});
  socket?.close();
  setAuthenticated(false);
});
$("#send").addEventListener("click", () => sendCommand());
$("#command").addEventListener("keydown", event => { if (event.key === "Enter") sendCommand(); });
$("#holdToTalk").addEventListener("pointerdown", () => {
  holdToTalkActive = true;
  startMicrophone(true).catch(showError);
});
$("#holdToTalk").addEventListener("pointerup", () => { holdToTalkActive = false; stopRecording(); });
$("#holdToTalk").addEventListener("pointerleave", () => { holdToTalkActive = false; stopRecording(); });
$("#toggleMic").addEventListener("click", () => {
  if (mediaRecorder?.state === "recording") stopRecording();
  else startMicrophone(false).catch(showError);
});
$("#language").addEventListener("change", () => {});
document.querySelectorAll(".voice-pill").forEach(button => button.addEventListener("click", () => {
  voiceGender = button.dataset.gender;
  document.querySelectorAll(".voice-pill").forEach(pill => pill.classList.toggle("primary", pill === button));
}));
$("#setVoice").addEventListener("click", async () => {
  try {
    const voice = await api("/api/voice", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: $("#language").value, gender: voiceGender }),
    });
    $("#voiceInfo").textContent = `Voice: ${voice.language}, ${voice.gender}`;
  } catch (error) { $("#voiceInfo").textContent = error.message; }
});
$("#ledToggle").addEventListener("click", () => invokeTool("set_led", {
  on: !ledOn, brightness: Number($("#ledBrightness").value),
}));
$("#reattachDevices").addEventListener("click", reattachDevices);
$("#ledBrightness").addEventListener("input", () => { $("#brightnessValue").textContent = $("#ledBrightness").value; });
$("#fanToggle").addEventListener("click", () => invokeTool("set_fan", {
  on: !fanOn, speed: Number($("#fanSpeed").value),
}));
$("#fanSpeed").addEventListener("input", () => { $("#fanSpeedValue").textContent = $("#fanSpeed").value; });
$("#apiBase").value = apiBase;
document.querySelectorAll("[data-route-link]").forEach(link => link.addEventListener("click", navigateRoute));
window.addEventListener("popstate", () => {
  applyRoute();
  if (currentRoute() === "connect" || currentRoute() === "secrets") loadConfigurationStatus();
});
checkSession().catch(() => setAuthenticated(false));
document.addEventListener("visibilitychange", () => {
  updateDashboardPresence(document.visibilityState === "visible");
  if (document.visibilityState !== "visible") renderSpeaking({ is_speaking: false });
});
window.addEventListener("pagehide", () => {
  if (!$("#app").hidden) {
    fetch(`${apiBase}/api/dashboard/presence`, {
      method: "POST",
      credentials: "include",
      keepalive: true,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dashboard_id: dashboardId, visible: false }),
    }).catch(() => {});
  }
});
setInterval(() => {
  if (!$("#app").hidden) {
    refreshStatus();
    loadApprovals();
    updateDashboardPresence();
  }
}, 5000);
