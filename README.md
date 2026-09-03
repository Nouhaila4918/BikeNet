# BikeNET

Quellcode und Konfigurationsdateien zur Bachelorarbeit:

**Konzeption und Entwicklung eines mobilen Sensornetzwerks zur Erfassung, Verbreitung und Visualisierung von Warninformationen**

## Komponenten

- `main.py` – BikeNET WarnApp
- `service.py` – Android-Foreground-Service
- `server.py` – Flask-Socket.IO-Server und Web-Dashboard
- `dangers.json` – persistente Gefahrencluster
- `buildozer.spec` – Android-Build-Konfiguration
- `extra_manifest.xml` – USB-Host-Konfiguration
- `ESP32-C3/main.c` – ESP32-C3-Firmware
- `ESP32-C3/CMakeLists.txt` – ESP-IDF-Konfiguration

Der ESP32-C3 ist im finalen BikeNET-Aufbau über USB-OTG direkt mit dem Android-Smartphone verbunden.
