
# BikeNET – Mobiles Warnsystem für den Radverkehr

Quellcode und Konfigurationsdateien zur Bachelorarbeit:

**Konzeption und Entwicklung eines mobilen Sensornetzwerks zur Erfassung, Verbreitung und Visualisierung von Warninformationen**

Fachhochschule Dortmund – Bachelor Elektrotechnik, 2026

## Projektbeschreibung

BikeNET ist ein mobiles Warnsystem zur Erhöhung der Sicherheit im Radverkehr. Das System verbindet einen ESP32-C3, eine Android-App und einen zentralen Server zur Erfassung, Verbreitung und Visualisierung von Gefahrenmeldungen.

## Komponenten

- `main.py` – BikeNET WarnApp
- `service.py` – Android-Foreground-Service
- `server.py` – Flask-Socket.IO-Server und Web-Dashboard
- `dangers.json` – persistente Gefahrencluster
- `buildozer.spec` – Android-Build-Konfiguration
- `extra_manifest.xml` – USB-Host-Konfiguration
- `ESP32-C3/main.c` – ESP32-C3-Firmware
- `ESP32-C3/CMakeLists.txt` – ESP-IDF-Konfiguration
- APK-Datei – Android-Anwendung für Testzwecke

Der ESP32-C3 ist im finalen BikeNET-Aufbau über USB-OTG direkt mit dem Android-Smartphone verbunden.

## Funktionen

- Erfassung und Übertragung von Gefahrenmeldungen
- GPS-basierte Standortbestimmung und Routenplanung
- Visualisierung von Warninformationen auf einer interaktiven Karte
- Freiwillige Warnungsfreigabe (Teilen AN/AUS)
- Android-Hintergrundbenachrichtigungen
- Standortbasierte Verteilung relevanter Warnmeldungen
- Serverseitige Gruppierung und Bestätigung von Gefahrenmeldungen
- Überwachung aktiver Fahrräder über ein Web-Dashboard

## Verwendete Technologien

- Embedded Systems und IoT
- ESP32-C3, ESP-IDF und C
- Python, Kivy und Kivy MapView
- Flask und Socket.IO
- USB-OTG und UART
- GPS und OSRM
- HTML, CSS und JavaScript
- Buildozer

## Projektvisualisierung

### BikeNET WarnApp

Android-App mit GPS-Navigation, Gefahrenwarnungen und freiwilliger Warnungsfreigabe (AN/AUS).

![BikeNET WarnApp](BikeNET%20WarnApp%20%28Teilen%20ANAUS%29.png)

### BikeNET Server-Dashboard

Zentrale Verwaltung aktiver Fahrräder, Gefahrenmeldungen und Warnungsverteilung unter Berücksichtigung der freiwilligen Warnungsfreigabe.

![BikeNET Server](Server-Dashboard%20%28Bike%201%20AN%2C%20Bike%202%20AUS%29.png)

### Systemtest

Funktions- und Kommunikationstest mit zwei Android-Smartphones und einem zentralen Flask-Socket.IO-Server.

![BikeNET Systemtest](bikenet-systemtest.webp)

## Demonstrationsvideo

[▶ BikeNET – Projektdemonstration ansehen](BikeNET.mp4)

## Projektergebnis

Die erfolgreiche Integration von Mikrocontroller, Android-App und Server ermöglicht die Erfassung, Übertragung und standortbasierte Visualisierung von Gefahrenmeldungen im Radverkehr.

Die Funktionsfähigkeit des Gesamtsystems wurde durch praktische Tests mit mehreren Smartphones nachgewiesen.
