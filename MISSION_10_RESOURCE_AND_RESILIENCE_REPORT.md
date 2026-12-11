# Mission 10 Resource and Resilience Report

**Classification: BLOCKED**

No target containers or model volumes were running, so actual CPU, memory,
model size, inference latency, restart behavior, and service independence
could not be measured.

Static evidence shows one combined assistant container launches one
Faster-Whisper process and one Kokoro process. No local model assets were
found. Agent Zero-owned model duplication cannot be ruled in or out until its
image is deployed and inspected.

Required live exercises:

- collect `docker stats` for Agent Zero, Home Assistant, assistant, STT, and
  TTS;
- record model volume sizes and process counts;
- restart each optional service independently;
- verify HA remains usable without Agent Zero and vice versa;
- measure transcription and synthesis latency.
