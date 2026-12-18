
# BikeNET

Quellcode und Konfigurationsdateien zur Bachelorarbeit:

**Konzeption und Entwicklung eines mobilen Sensornetzwerks zur Erfassung, Verbreitung und Visualisierung von Warninformationen**

Fachhochschule Dortmund – Bachelor Elektrotechnik, 2026

## Projektbeschreibung

BikeNET ist ein mobiles Warnsystem zur Erhöhung der Sicherheit im Radverkehr. Das System ermöglicht die Erfassung, Verbreitung und Visualisierung von Gefahrenmeldungen durch die Vernetzung eines ESP32-C3, einer Android-App und eines zentralen Servers.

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

## Funktionen

- Erfassung und Übertragung von Gefahrenmeldungen
- GPS-basierte Standortbestimmung und Routenplanung
- Visualisierung von Warninformationen auf einer interaktiven Karte
- Freiwillige Warnungsfreigabe (Teilen AN/AUS)
- Android-Hintergrundbenachrichtigungen
- Standortbasierte Verteilung von Gefahrenwarnungen
- Serverseitige Gruppierung und Bestätigung von Gefahrenmeldungen

## Verwendete Technologien

- ESP32-C3, ESP-IDF und C
- Python, Kivy und Kivy MapView
- Flask und Socket.IO
- USB-OTG und UART
- GPS und OSRM
- HTML, CSS und JavaScript
- Buildozer

## Projektvisualisierung

### BikeNET WarnApp

Benutzeroberfläche mit GPS-Navigation, Gefahrenwarnungen und freiwilliger Warnungsfreigabe (AN/AUS).

![BikeNET WarnApp](bikenet-app.webp)

### BikeNET Server

Web-Dashboard zur Verwaltung aktiver Fahrräder, Gefahrenmeldungen und Warnungsverteilung.

![BikeNET Server](bikenet-server.webp)

### Systemtest

Funktions- und Kommunikationstest mit zwei Smartphones und einem zentralen Server.

![BikeNET Systemtest](bikenet-systemtest.webp)

## Demonstrationsvideo

[▶ BikeNET – Projektdemonstration](BikeNET.mp4)
