# Mission 08 Rollback Guide

1. Stop the assistant deployment without deleting volumes:

   ```sh
   docker compose -f server/docker/docker-compose.yml stop
   ```

2. Revert this migration commit or working-tree diff using the repository’s
   normal review process. Do not use `git reset --hard` and do not delete
   `agent-zero-data`, `home-assistant-config`, `voice-settings`,
   `whisper-models`, or `kokoro-models`.

3. Restore the prior `.env` from a protected deployment backup if compatibility
   with an old Hermes client is required. Never print or commit it.

4. Rebuild and validate:

   ```sh
   cp server/docker/.env.example server/docker/.env
   docker compose -f server/docker/docker-compose.yml config --quiet
   pytest -q
   ```

5. Existing ESP32 NVS data remains available because the legacy namespace was
   not erased. Re-flash only after confirming the desired firmware image and
   preserving device credentials.

Rollback restores the pre-Mission-08 architecture; it is not the recommended
steady state because it reintroduces duplicate general-purpose engines.
