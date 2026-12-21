// AIRAVAT-SURAKSHA — ESP32-CAM Snapshot Server Firmware (AI-Thinker Pinout)
// Hosts a local password-protected Wi-Fi Access Point and serves authenticated
// JPEG snapshots on GET /capture and camera diagnostics on GET /health.

#ifndef AIRAVAT_BUILD_CONTROLLER

// ============================================================================
// 1. REQUIRED LIBRARIES
// ============================================================================
#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include "esp_camera.h"

// ============================================================================
// 2. PIN CONFIGURATION (AI-THINKER ESP32-CAM)
// ============================================================================
const int PIN_CAM_PWDN  = 32;
const int PIN_CAM_RESET = -1;
const int PIN_CAM_XCLK  = 0;
const int PIN_CAM_SIOD  = 26;
const int PIN_CAM_SIOC  = 27;
const int PIN_CAM_Y9    = 35;
const int PIN_CAM_Y8    = 34;
const int PIN_CAM_Y7    = 39;
const int PIN_CAM_Y6    = 36;
const int PIN_CAM_Y5    = 21;
const int PIN_CAM_Y4    = 19;
const int PIN_CAM_Y3    = 18;
const int PIN_CAM_Y2    = 5;
const int PIN_CAM_VSYNC = 25;
const int PIN_CAM_HREF  = 23;
const int PIN_CAM_PCLK  = 22;

// ============================================================================
// 3. USER-CONFIGURABLE SETTINGS
// ============================================================================
// IMPORTANT: Change these credentials before flashing for bench or field use.
const char* WIFI_AP_SSID     = "AIRAVAT-NODE-01";
const char* WIFI_AP_PASSWORD = "CHANGE_ME_LOCAL_WPA2";
const char* CAMERA_API_TOKEN = "CHANGE_ME_LOCAL_CAMERA_TOKEN";

const unsigned long SERIAL_BAUD_RATE = 115200;
const int           HTTP_SERVER_PORT = 80;
const int           JPEG_QUALITY     = 12;  // 10-63 (lower = higher quality)

// ============================================================================
// 4. GLOBAL VARIABLES
// ============================================================================
WebServer httpServer(HTTP_SERVER_PORT);
bool cameraReady = false;
int consecutiveFailures = 0;

// ============================================================================
// 5. CAMERA INITIALIZATION
// ============================================================================
bool initCameraModule() {
  camera_config_t config = {};
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0       = PIN_CAM_Y2;
  config.pin_d1       = PIN_CAM_Y3;
  config.pin_d2       = PIN_CAM_Y4;
  config.pin_d3       = PIN_CAM_Y5;
  config.pin_d4       = PIN_CAM_Y6;
  config.pin_d5       = PIN_CAM_Y7;
  config.pin_d6       = PIN_CAM_Y8;
  config.pin_d7       = PIN_CAM_Y9;
  config.pin_xclk     = PIN_CAM_XCLK;
  config.pin_pclk     = PIN_CAM_PCLK;
  config.pin_vsync    = PIN_CAM_VSYNC;
  config.pin_href     = PIN_CAM_HREF;
  config.pin_sccb_sda = PIN_CAM_SIOD;
  config.pin_sccb_scl = PIN_CAM_SIOC;
  config.pin_pwdn     = PIN_CAM_PWDN;
  config.pin_reset    = PIN_CAM_RESET;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size   = psramFound() ? FRAMESIZE_SVGA : FRAMESIZE_CIF;
  config.jpeg_quality = JPEG_QUALITY;
  config.fb_count     = psramFound() ? 2 : 1;

  return (esp_camera_init(&config) == ESP_OK);
}

// ============================================================================
// 6. HELPER FUNCTIONS
// ============================================================================
bool isValidJpegBytes(const uint8_t* buf, size_t len) {
  if (buf == nullptr || len < 4) {
    return false;
  }
  bool hasStart = (buf[0] == 0xFF && buf[1] == 0xD8);
  bool hasEnd   = (buf[len - 2] == 0xFF && buf[len - 1] == 0xD9);
  return hasStart && hasEnd;
}

// ============================================================================
// 7. COMMUNICATION FUNCTIONS (HTTP HANDLERS)
// ============================================================================
bool isRequestAuthorized();  // Forward declaration from Safety Functions

void handleHealthRequest() {
  if (!isRequestAuthorized()) {
    httpServer.send(401, "application/json", "{\"error\":\"unauthorized\"}");
    return;
  }
  char response[160];
  snprintf(
      response,
      sizeof(response),
      "{\"camera\":\"%s\",\"psram\":%s,\"uptime_ms\":%lu,\"failures\":%d}",
      cameraReady ? "ok" : "unavailable",
      psramFound() ? "true" : "false",
      millis(),
      consecutiveFailures);
  httpServer.send(200, "application/json", response);
}

void handleCaptureRequest() {
  if (!isRequestAuthorized()) {
    httpServer.send(401, "text/plain", "Unauthorized");
    return;
  }
  if (!cameraReady) {
    cameraReady = initCameraModule();
    if (!cameraReady) {
      httpServer.send(503, "text/plain", "Camera not initialized");
      return;
    }
  }

  camera_fb_t* fb = esp_camera_fb_get();
  if (fb == nullptr) {
    consecutiveFailures++;
    if (consecutiveFailures >= 3) {
      esp_camera_deinit();
      cameraReady = initCameraModule();
    }
    httpServer.send(503, "text/plain", "Camera capture failed");
    return;
  }

  if (!isValidJpegBytes(fb->buf, fb->len)) {
    esp_camera_fb_return(fb);
    consecutiveFailures++;
    httpServer.send(502, "text/plain", "Corrupt JPEG frame");
    return;
  }

  consecutiveFailures = 0;
  httpServer.sendHeader("Content-Disposition", "inline; filename=capture.jpg");
  httpServer.sendHeader("X-Capture-Timestamp-Ms", String(millis()));
  httpServer.send_P(200, "image/jpeg", reinterpret_cast<const char*>(fb->buf), fb->len);
  esp_camera_fb_return(fb);
}

// ============================================================================
// 8. SAFETY FUNCTIONS (AUTH & CONSTANT-TIME TOKEN CHECK)
// ============================================================================
bool tokensMatchConstantTime(const String& provided, const char* expected) {
  size_t expectedLen = strlen(expected);
  if (provided.length() != expectedLen || expectedLen == 0) {
    return false;
  }
  uint8_t diff = 0;
  for (size_t i = 0; i < expectedLen; i++) {
    diff |= static_cast<uint8_t>(provided[i]) ^ static_cast<uint8_t>(expected[i]);
  }
  return diff == 0;
}

bool isRequestAuthorized() {
  if (!httpServer.hasHeader("X-Auth-Token")) {
    return false;
  }
  return tokensMatchConstantTime(httpServer.header("X-Auth-Token"), CAMERA_API_TOKEN);
}

// ============================================================================
// 9. SETUP
// ============================================================================
void setup() {
  Serial.begin(SERIAL_BAUD_RATE);
  cameraReady = initCameraModule();

  WiFi.mode(WIFI_AP);
  WiFi.softAP(WIFI_AP_SSID, WIFI_AP_PASSWORD);

  const char* authHeaders[] = {"X-Auth-Token"};
  httpServer.collectHeaders(authHeaders, 1);
  httpServer.on("/health", HTTP_GET, handleHealthRequest);
  httpServer.on("/capture", HTTP_GET, handleCaptureRequest);
  httpServer.begin();

  Serial.printf("{\"status\":\"cam_boot\",\"camera_ready\":%s,\"ap_ip\":\"%s\"}\n",
                cameraReady ? "true" : "false",
                WiFi.softAPIP().toString().c_str());
}

// ============================================================================
// 10. LOOP
// ============================================================================
void loop() {
  httpServer.handleClient();
}

#endif // AIRAVAT_BUILD_CONTROLLER
