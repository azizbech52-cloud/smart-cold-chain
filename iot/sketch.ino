// SMART COLD CHAIN - ESP32 + DS18B20 + buzzer + GPS simule (Wokwi)
// Fonctionne SEUL (Serial Monitor) ; envoie aussi au serveur si SERVER_URL est renseigne.
#include <WiFi.h>
#include <HTTPClient.h>
#include <OneWire.h>
#include <DallasTemperature.h>

#define ONE_WIRE_BUS 4
#define BUZZER_PIN 5

// ---- Reseau (Wokwi fournit le Wi-Fi "Wokwi-GUEST") ----
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";
// Laisser vide pour tester sans serveur. Wokwi ne voit pas localhost :
// utiliser une URL publique (ex: https://xxxx.ngrok-free.app) vers le serveur FastAPI.
const char* SERVER_URL = "";
const char* TRANSPORT_ID = "TRUCK-01";

const float TEMP_MIN = 2.0, TEMP_MAX = 8.0;
const unsigned long MAX_EXCURSION_MS = 30000;  // rupture apres 30 s hors plage (demo)

OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature sensors(&oneWire);

// GPS simule : trajet Paris -> Lyon, 1 point par mesure
const float ROUTE[][2] = {{48.8566,2.3522},{47.9,3.5},{47.3,4.8},{46.2,4.8},{45.764,4.8357}};
const int NSEG = 4;
int step = 0;
const int TOTAL_STEPS = 120;

unsigned long excursionStart = 0;
bool inExcursion = false;

void gpsSimule(float &lat, float &lon) {
  float frac = (float)(step % TOTAL_STEPS) / TOTAL_STEPS * NSEG;
  int seg = (int)frac; if (seg >= NSEG) seg = NSEG - 1;
  float f = frac - seg;
  lat = ROUTE[seg][0] + (ROUTE[seg+1][0] - ROUTE[seg][0]) * f;
  lon = ROUTE[seg][1] + (ROUTE[seg+1][1] - ROUTE[seg][1]) * f;
}

void sendToServer(float t, float lat, float lon, bool &buzzerFromServer) {
  if (strlen(SERVER_URL) == 0 || WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.begin(String(SERVER_URL) + "/api/readings");
  http.addHeader("Content-Type", "application/json");
  String body = "{\"transport_id\":\"" + String(TRANSPORT_ID) + "\",\"temperature\":" + String(t, 2) +
                ",\"lat\":" + String(lat, 5) + ",\"lon\":" + String(lon, 5) + "}";
  int code = http.POST(body);
  Serial.printf("HTTP %d\n", code);
  if (code == 200 && http.getString().indexOf("\"buzzer\":true") >= 0) buzzerFromServer = true;
  http.end();  // si code < 0 : reseau coupe, le sketch continue en autonome
}

void setup() {
  Serial.begin(115200);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);
  sensors.begin();
  Serial.println("SMART COLD CHAIN - demarrage");
  if (strlen(SERVER_URL) > 0) {
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < 8000) { delay(300); Serial.print("."); }
    Serial.println(WiFi.status() == WL_CONNECTED ? "\nWi-Fi OK" : "\nWi-Fi KO (mode autonome)");
  }
}

void loop() {
  sensors.requestTemperatures();
  float t = sensors.getTempCByIndex(0);
  if (t == DEVICE_DISCONNECTED_C) {          // validation : capteur debranche (-127)
    Serial.println("ERREUR: capteur DS18B20 non detecte");
    delay(2000);
    return;
  }

  float lat, lon;
  gpsSimule(lat, lon);
  step++;

  bool outOfRange = (t > TEMP_MAX || t < TEMP_MIN);
  if (outOfRange && !inExcursion) { inExcursion = true; excursionStart = millis(); }
  if (!outOfRange) inExcursion = false;
  bool localBreach = inExcursion && (millis() - excursionStart >= MAX_EXCURSION_MS);

  bool serverBuzzer = false;
  sendToServer(t, lat, lon, serverBuzzer);

  // Alerte locale (marche meme sans reseau) OU decision du serveur
  digitalWrite(BUZZER_PIN, (localBreach || serverBuzzer) ? HIGH : LOW);

  Serial.printf("T=%.2f C | GPS=%.4f,%.4f | %s\n", t, lat, lon,
                localBreach ? "RUPTURE (buzzer)" : (outOfRange ? "HORS PLAGE" : "NORMAL"));
  delay(2000);
}
