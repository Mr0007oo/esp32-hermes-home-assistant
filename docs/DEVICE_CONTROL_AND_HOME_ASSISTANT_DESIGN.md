# Device Control and Home Assistant Design

Home Assistant is the source of truth for entities, services and state. Routine commands call the appropriate service and verify the resulting entity state. A response is success only after acknowledgement/state verification. The existing ESP32 approval queue is retained only for legacy direct-ESP32 sensitive operations; it is not required for ordinary HA commands.
