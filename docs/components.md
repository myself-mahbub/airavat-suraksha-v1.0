# Hardware Components (BOM)

> The list below describes one prototype node. Exact breakout board revisions, vendor part numbers, and electrical limits are **To Be Verified** against purchased datasheets.

| Item | Qty. | Function | Interface / Notes |
|---|---:|---|---|
| ESP32 Development Board (DevKit) | 1 | Main controller (`esp32/controller.ino`) | 3.3 V logic; USB Serial, I²C, UART1, UART2, ADC1 |
| ESP32-CAM (AI-Thinker) | 1 | Local JPEG snapshot server (`esp32/camera.ino`) | Local Wi-Fi AP; requires 5 V / >= 500 mA supply |
| VL53L1X Breakout | 1 | Close-range Time-of-Flight distance sensor | I²C (`0x29`), 3.3 V compatible |
| MPU6050 Breakout | 1 | 3-axis accelerometer + gyroscope | I²C (`0x68` / `0x69`), rigid mounting required |
| PIR Motion Sensor | 1 | Passive infrared motion trigger | Digital output (verify 3.3 V logic compatibility) |
| Vibration Sensor Module | 1 | Independent vibration pulse trigger | Digital comparator output on `GPIO26` ISR |
| GPS/GNSS Receiver (e.g., u-blox) | 1 | Node coordinates & NMEA time | UART (`9600` baud assumed, To Be Verified) |
| SIM800L 2G GSM Module + Antenna | 1 | SMS alert submission | UART (`9600` baud); dedicated 3.4–4.4 V, 2 A burst rail |
| Warning Indicator / Buzzer + MOSFET Driver | 1 set | Human-side local warning (disabled by default) | Logic-level MOSFET/transistor + gate pull-down resistor |
| Battery Pack + BMS + Fuse + Disconnect | 1 set | Energy storage & protection | Chemistry/capacity/BMS **To Be Verified** |
| Solar Panel + Charge Controller | 1 set | Solar charging subsystem | Sized from measured daily Wh load (**To Be Verified**) |
| Python-Capable Host | 1 | Runs `backend/main.py` & local review dashboard | Connected via USB Serial (`115200` baud) & local Wi-Fi |
