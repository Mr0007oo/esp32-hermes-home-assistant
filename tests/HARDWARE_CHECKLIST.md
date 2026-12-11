# Hardware test checklist

- [ ] Confirm ESP32 board variant and USB/serial driver before first flash.
- [ ] Review all GPIO constants in `firmware/esp32/src/main.cpp`; adapt to the
      microphone, speaker, ultrasonic module, and motor driver.
- [ ] Confirm TRIG/ECHO GPIO 25/26, PCA9685 I2C GPIO 21/22, status LED GPIO 18,
      fan PWM GPIO 19, mic GPIO 27/32/33, and speaker GPIO 14/13/23 match the
      board wiring.
- [ ] Verify all PCA9685 outputs CH0–CH15 are named, report I2C GPIO 21/22,
      and move each configured servo through clamped open/close angles.
- [ ] Disconnect and reconnect the ultrasonic module and PCA9685, then use
      **Re-attach / Re-probe** on both dashboards to verify presence refreshes.
- [ ] Confirm dynamic GPIO registration rejects strapping, input-only, flash,
      fixed-function, and already-assigned pins; check registered names survive
      a reboot from NVS.
- [ ] Keep ultrasonic ECHO within the ESP32's 3.3 V input limit (use a divider
      or level shifter for 5 V sensors).
- [ ] Connect fan/motor only through an appropriately rated driver, with a
      shared ground and flyback protection where required; never power it from
      an ESP32 GPIO.
- [ ] Check the 3.3 V supply budget and common ground for I2S devices.
- [ ] Flash, inspect serial boot logs, and verify fallback `Assistant-Setup` AP.
- [ ] Scan Wi-Fi, save credentials, reboot, and verify NVS auto-connect.
- [ ] Store the same `ESP32_API_KEY` and `DEVICE_ID` as the backend; verify
      heartbeat requests include both headers and missing/incorrect keys fail.
- [ ] Verify ultrasonic readings and disconnected/no-echo reporting.
- [ ] Test LED on/off and fan off/PWM speed on the motor driver.
- [ ] Verify microphone capture/STT upload and speaker playback with the
      configured backend and loaded speech models.
- [ ] Confirm periodic heartbeat, capability `connected` status, browser
      WebSocket updates, Agent Zero task events, and TTS language/gender.
- [ ] Open and close both dashboards during TTS playback; the JARVIS animation
      must only be active while at least one visible dashboard is present.
- [ ] From both dashboards, inspect a pending approval's exact command/context;
      approve and reject actions, verify only approval executes hardware
      changes, and confirm expired approvals cannot execute.
- [ ] Test recovery after backend loss and Wi-Fi loss; confirm controls do not
      report successful remote operations when the backend returns an error.
