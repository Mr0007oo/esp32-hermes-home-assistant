# Voice and Audio Pipeline

Faster-Whisper handles transcription. Kokoro provides multilingual synthesis. A strict registry maps server language codes to official Kokoro pipeline codes. French has only a verified female voice; no male French voice is claimed.

The pipeline must use sentence segmentation, bounded buffering, 24 kHz Kokoro output, per-client ownership, cancellation, and priority scheduling. Reconnects must receive fresh task state only, never replayed audio.
