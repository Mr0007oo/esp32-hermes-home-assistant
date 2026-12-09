import { ESPLoader, Transport } from "https://unpkg.com/esptool-js@0.5.6/bundle.js";

const $ = selector => document.querySelector(selector);
const log = (message) => {
  $("#console").textContent += `${new Date().toLocaleTimeString()} ${message}\n`;
  $("#console").scrollTop = $("#console").scrollHeight;
};
let manifest;
let port;
let transport;
let loader;
let images = [];
let monitoring = false;
let monitorReader;
let apiBase = window.location.hostname.endsWith(".github.io") ? "" : window.location.origin;

async function loadBranding() {
  const response = await fetch(`${apiBase}/api/capabilities`);
  if (!response.ok) throw new Error(`Could not load capabilities: ${response.status}`);
  const capabilities = await response.json();
  document.title = `${capabilities.dashboard_title} | Firmware Flasher`;
  $("#pageTitle").textContent = `${capabilities.assistant_name} | Firmware Flasher`;
  $("#branding").textContent =
    `${capabilities.dashboard_title} | Created by ${capabilities.creator_name} (${capabilities.creator_details})`;
}

$("#apiBase").value = apiBase;
$("#loadBranding").addEventListener("click", async () => {
  apiBase = $("#apiBase").value.trim().replace(/\/$/, "");
  try { await loadBranding(); }
  catch (error) { log(`Branding error: ${error.message}`); }
});

async function loadManifest(source, baseUrl) {
  const response = await fetch(source);
  if (!response.ok) throw new Error(`Could not load manifest: ${response.status}`);
  manifest = await response.json();
  const build = manifest.builds?.[0];
  if (!build?.parts?.length) throw new Error("Manifest must contain at least one build with flash parts.");
  images = await Promise.all(build.parts.map(async part => {
    const url = new URL(part.path, baseUrl || source);
    const binary = await fetch(url);
    if (!binary.ok) throw new Error(`Could not load ${part.path}: ${binary.status}`);
    return { address: part.offset, data: await binary.arrayBuffer(), label: part.path };
  }));
  $("#manifestStatus").textContent = `${manifest.name} ${manifest.version} — ${build.name} (${images.length} images)`;
  $("#parts").textContent = images.map(part => `${part.label} @ 0x${part.address.toString(16)} (${part.data.byteLength} bytes)`).join("\n");
  $("#flash").disabled = !loader;
}

$("#defaultManifest").addEventListener("click", async () => {
  try { await loadManifest("./manifest.json", new URL("./manifest.json", location.href)); }
  catch (error) { log(`Manifest error: ${error.message}`); }
});
$("#manifestFile").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    manifest = JSON.parse(await file.text());
    const build = manifest.builds?.[0];
    if (!build?.parts?.length) throw new Error("Manifest must contain at least one build with flash parts.");
    images = await Promise.all(build.parts.map(async part => {
      const binary = await fetch(part.path);
      if (!binary.ok) throw new Error(`Could not load ${part.path}; browser manifests require fetchable image URLs.`);
      return { address: part.offset, data: await binary.arrayBuffer(), label: part.path };
    }));
    $("#manifestStatus").textContent = `${manifest.name} ${manifest.version} — ${build.name}`;
    $("#parts").textContent = images.map(part => `${part.label} @ 0x${part.address.toString(16)} (${part.data.byteLength} bytes)`).join("\n");
    $("#flash").disabled = !loader;
  } catch (error) { log(`Manifest error: ${error.message}`); }
});
$("#binaryFile").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file) return;
  const address = Number.parseInt($("#binaryAddress").value, 0);
  if (!Number.isInteger(address) || address < 0) { log("Flash address must be a valid non-negative integer."); return; }
  images = [{ address, data: await file.arrayBuffer(), label: file.name }];
  $("#manifestStatus").textContent = `Single binary selected: ${file.name}`;
  $("#parts").textContent = `${file.name} @ 0x${address.toString(16)} (${file.size} bytes)`;
  $("#flash").disabled = !loader;
});

$("#connect").addEventListener("click", async () => {
  if (!("serial" in navigator)) { log("Web Serial is unavailable. Use Chrome or Edge on HTTPS/localhost."); return; }
  try {
    port = await navigator.serial.requestPort();
    transport = new Transport(port, true);
    const terminal = { clean() {}, writeLine: log, write: data => { $("#console").textContent += data; } };
    loader = new ESPLoader({ transport, baudrate: 460800, terminal });
    const chip = await loader.main();
    log(`Connected to ${chip}. Put the board into download mode if connection times out.`);
    $("#flash").disabled = images.length === 0;
  } catch (error) { log(`Serial connection failed: ${error.message}`); }
});

$("#flash").addEventListener("click", async () => {
  if (!loader || !images.length) return;
  if (!confirm("Flash the selected images to this ESP32? Existing firmware may be overwritten.")) return;
  try {
    await loader.writeFlash({
      fileArray: images.map(image => ({ data: new Uint8Array(image.data), address: image.address })),
      flashSize: "keep",
      eraseAll: false,
      compress: true,
      reportProgress: (_file, written, total) => {
        const percent = total ? Math.floor(written / total * 100) : 0;
        $("#progress").value = percent;
        $("#progressText").textContent = `${percent}%`;
      },
    });
    log("Flashing completed successfully.");
    $("#monitor").disabled = false;
  } catch (error) { log(`Flash failed: ${error.message}`); }
});

$("#monitor").addEventListener("click", async () => {
  if (monitoring) {
    monitoring = false;
    await monitorReader?.cancel();
    monitorReader?.releaseLock();
    monitorReader = undefined;
    $("#monitor").textContent = "Start serial monitor";
    return;
  }
  try {
    await transport.disconnect();
    try { await port.open({ baudRate: 115200 }); }
    catch (error) {
      if (error.name !== "InvalidStateError") throw error;
    }
    monitorReader = port.readable.getReader();
    monitoring = true;
    $("#monitor").textContent = "Stop serial monitor";
    const decoder = new TextDecoder();
    while (monitoring) {
      const { value, done } = await monitorReader.read();
      if (done) break;
      if (value) $("#console").textContent += decoder.decode(value, { stream: true });
      $("#console").scrollTop = $("#console").scrollHeight;
    }
  } catch (error) {
    log(`Serial monitor failed: ${error.message}`);
    monitoring = false;
    $("#monitor").textContent = "Start serial monitor";
  }
});
