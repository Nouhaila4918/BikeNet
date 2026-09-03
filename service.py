"""Android-Foreground-Service von BikeNET.

Liest Gefahrenmeldungen des ESP32-C3 direkt über USB-OTG, erzeugt Android-
Benachrichtigungen, überträgt freigegebene Warnungen an den Socket.IO-Server
und stellt das aktuelle Ereignis für main.py bereit. BLE und eine Laptop-
Serial-Bridge werden nicht verwendet.
"""

import json
import os
import threading
import time

import socketio

SERVER_URL = "https://exponent-embassy-wanted.ngrok-free.dev"
APP_TOKEN = "bikenet-demo-token-2026"
BIKE_ID = "bike_app_01"
LAT = 51.5136
LON = 7.4653
SHARE_WARNINGS = True
USB_BAUDRATE = 115200

SERIAL_PORT = None
USB_CONNECTION = None
LAST_USB_PAYLOAD = ""
LAST_USB_PAYLOAD_TIME = 0.0
LAST_LOCAL_DANGER_TYPE = ""
LAST_LOCAL_DANGER_TIME = 0.0
LAST_POSITION_SEND = 0.0

DANGER_TYPES = {
    "SCHLAGLOCH": ("pothole", "Schlagloch"),
    "FAHRBAHN": ("pothole", "Schlagloch"),
    "POTHOLE": ("pothole", "Schlagloch"),
    "UEBERHOLEN": ("critical_overtaking", "Überholen"),
    "ÜBERHOLEN": ("critical_overtaking", "Überholen"),
    "ABSTAND": ("critical_overtaking", "Überholen"),
    "BREMSUNG": ("hard_braking", "Bremsung"),
    "BREMSEN": ("hard_braking", "Bremsung"),
    "BEWEGUNG": ("hard_braking", "Bremsung"),
    "FEINSTAUB": ("air_quality", "Feinstaub"),
    "LUFT": ("air_quality", "Feinstaub"),
    "ROLLSPLITT": ("loose_gravel", "Rutschgefahr"),
    "GRAVEL": ("loose_gravel", "Rutschgefahr"),
    "DOORING": ("dooring_zone", "Autotür"),
    "AUTOTUER": ("dooring_zone", "Autotür"),
    "AUTOTÜR": ("dooring_zone", "Autotür"),
    "BAUSTELLE": ("construction", "Baustelle"),
    "ENGPASS": ("construction", "Baustelle"),
    "GLATTEIS": ("black_ice", "Glätte"),
    "EIS": ("black_ice", "Glätte"),
    "SCHIENEN": ("tram_tracks", "Schienen"),
    "SCHIENE": ("tram_tracks", "Schienen"),
    "TRAM": ("tram_tracks", "Schienen"),
}


def get_context():
    from jnius import autoclass

    PythonService = autoclass("org.kivy.android.PythonService")
    service = PythonService.mService
    if service is None:
        raise RuntimeError("Android PythonService ist nicht verfügbar.")
    return service.getApplicationContext()


def data_dir():
    return str(get_context().getFilesDir().getAbsolutePath())


def atomic_write_json(filename, data):
    path = os.path.join(data_dir(), filename)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False)
    os.replace(tmp_path, path)


def load_argument():
    global SERVER_URL, BIKE_ID, LAT, LON, SHARE_WARNINGS, USB_BAUDRATE

    raw = os.environ.get("PYTHON_SERVICE_ARGUMENT", "")
    if not raw:
        return

    try:
        data = json.loads(raw)
        SERVER_URL = str(data.get("server_url", SERVER_URL))
        BIKE_ID = str(data.get("bike_id", BIKE_ID))
        LAT = float(data.get("lat", LAT))
        LON = float(data.get("lon", LON))
        SHARE_WARNINGS = bool(data.get("share_warnings", SHARE_WARNINGS))
        USB_BAUDRATE = int(data.get("baudrate", USB_BAUDRATE))
        print("[SERVICE] Argument geladen:", data)
    except Exception as exc:
        print("[SERVICE] Argument konnte nicht gelesen werden:", exc)


def read_ride_state():
    global BIKE_ID, LAT, LON, SHARE_WARNINGS

    path = os.path.join(data_dir(), "ride_state.json")
    if not os.path.exists(path):
        return {
            "ride_active": False,
            "bike_id": BIKE_ID,
            "lat": LAT,
            "lon": LON,
            "share_warnings": SHARE_WARNINGS,
        }

    try:
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)

        BIKE_ID = str(state.get("bike_id", BIKE_ID))
        LAT = float(state.get("lat", LAT))
        LON = float(state.get("lon", LON))
        SHARE_WARNINGS = bool(state.get("share_warnings", SHARE_WARNINGS))
        return state
    except Exception as exc:
        print("[SERVICE] ride_state konnte nicht gelesen werden:", exc)
        return {
            "ride_active": False,
            "bike_id": BIKE_ID,
            "lat": LAT,
            "lon": LON,
            "share_warnings": SHARE_WARNINGS,
        }


def write_usb_status(connected, text, details=""):
    try:
        atomic_write_json(
            "usb_status.json",
            {
                "connected": bool(connected),
                "text": str(text),
                "details": str(details),
                "timestamp": time.time(),
            },
        )
    except Exception as exc:
        print("[SERVICE] USB-Status konnte nicht geschrieben werden:", exc)


def write_event(danger, source_text):
    try:
        atomic_write_json(
            "usb_event.json",
            {
                "event_id": str(time.time_ns()),
                "source_text": str(source_text),
                "danger": danger,
                "timestamp": time.time(),
            },
        )
    except Exception as exc:
        print("[SERVICE] Ereignisdatei konnte nicht geschrieben werden:", exc)


def android_notification(title, message):
    """Erzeugt eine Android-Warnbenachrichtigung mit hoher Priorität."""
    try:
        from jnius import autoclass

        context = get_context()
        BuildVersion = autoclass("android.os.Build$VERSION")
        PendingIntent = autoclass("android.app.PendingIntent")
        Notification = autoclass("android.app.Notification")
        NotificationManager = autoclass("android.app.NotificationManager")
        NotificationChannel = autoclass("android.app.NotificationChannel")
        Context = autoclass("android.content.Context")
        Builder = autoclass("android.app.Notification$Builder")

        channel_id = "bikenet_usb_warning_v1"
        manager = context.getSystemService(Context.NOTIFICATION_SERVICE)

        if BuildVersion.SDK_INT >= 26:
            channel = NotificationChannel(
                channel_id,
                "BikeNET USB-Warnungen",
                NotificationManager.IMPORTANCE_HIGH,
            )
            channel.setDescription("Gefahrenwarnungen des BikeNET-Sensors")
            channel.enableVibration(True)
            channel.enableLights(True)
            manager.createNotificationChannel(channel)
            builder = Builder(context, channel_id)
        else:
            builder = Builder(context)

        package_manager = context.getPackageManager()
        launch_intent = package_manager.getLaunchIntentForPackage(
            context.getPackageName()
        )

        flags = PendingIntent.FLAG_UPDATE_CURRENT
        if BuildVersion.SDK_INT >= 23:
            flags |= PendingIntent.FLAG_IMMUTABLE

        pending_intent = PendingIntent.getActivity(
            context, 25001, launch_intent, flags
        )

        icon = int(context.getApplicationInfo().icon)
        if icon == 0:
            icon = 17301642

        builder.setSmallIcon(icon)
        builder.setContentTitle(str(title))
        builder.setContentText(str(message))
        builder.setStyle(
            autoclass("android.app.Notification$BigTextStyle")().bigText(
                str(message)
            )
        )
        builder.setContentIntent(pending_intent)
        builder.setAutoCancel(True)
        builder.setOngoing(False)
        builder.setDefaults(Notification.DEFAULT_ALL)
        builder.setCategory(Notification.CATEGORY_ALARM)

        if BuildVersion.SDK_INT >= 21:
            builder.setPriority(Notification.PRIORITY_MAX)
            builder.setVisibility(Notification.VISIBILITY_PUBLIC)

        if BuildVersion.SDK_INT >= 26:
            builder.setTimeoutAfter(8000)

        notification_id = int(time.time() * 1000) % 2_000_000_000
        manager.notify(notification_id, builder.build())
        print("[SERVICE] Notification gesendet:", title, message)
        return True

    except Exception as exc:
        print("[SERVICE] Notification Fehler:", exc)
        return False


def normalize_danger(data, use_own_position=False):
    state = read_ride_state()

    if not isinstance(data, dict):
        data = {"type": "unknown", "message": str(data)}

    danger_type = str(data.get("type", "unknown"))
    message = str(data.get("message") or data.get("text") or "Gefahr")

    if use_own_position:
        lat = float(state.get("lat", LAT))
        lon = float(state.get("lon", LON))
    else:
        lat = float(data.get("lat", state.get("lat", LAT)))
        lon = float(data.get("lon", state.get("lon", LON)))

    return {
        "type": danger_type,
        "message": message,
        "lat": lat,
        "lon": lon,
        "source": str(data.get("source", "server")),
        "bike_id": str(data.get("bike_id", BIKE_ID)),
    }


def parse_usb_payload(payload):
    """Wandelt eine TYPE|Nachricht-Meldung in eine BikeNET-Gefahrenmeldung um."""
    state = read_ride_state()
    parts = [part.strip() for part in payload.split("|")]
    raw_type = parts[0].upper() if parts else "UNKNOWN"

    danger_type, default_message = DANGER_TYPES.get(
        raw_type, ("unknown", "Gefahr")
    )
    message = parts[1] if len(parts) > 1 and parts[1] else default_message

    # Die Position stammt vom Smartphone und nicht aus der ESP32-Meldung.
    return {
        "type": danger_type,
        "message": message,
        "lat": float(state.get("lat", LAT)),
        "lon": float(state.get("lon", LON)),
        "source": "esp32_usb",
        "bike_id": str(state.get("bike_id", BIKE_ID)),
    }


def extract_payload(line):
    line = line.strip().replace("\x00", "")
    if not line:
        return None

    if "BIKENET:" in line:
        return line.split("BIKENET:", 1)[1].strip()

    old_prefix = "BikeNET-Warnung gesendet:"
    if old_prefix in line:
        return line.split(old_prefix, 1)[1].strip()

    # Strukturierte Meldung auch ohne Log-Präfix akzeptieren.
    first = line.split("|", 1)[0].strip().upper()
    if "|" in line and first in DANGER_TYPES:
        return line

    return None


def process_usb_line(line):
    global LAST_USB_PAYLOAD, LAST_USB_PAYLOAD_TIME
    global LAST_LOCAL_DANGER_TYPE, LAST_LOCAL_DANGER_TIME

    payload = extract_payload(line)
    if not payload:
        return

    now = time.time()
    if payload == LAST_USB_PAYLOAD and now - LAST_USB_PAYLOAD_TIME < 2.0:
        return

    LAST_USB_PAYLOAD = payload
    LAST_USB_PAYLOAD_TIME = now

    state = read_ride_state()
    if not bool(state.get("ride_active", False)):
        print("[SERVICE] USB-Meldung ignoriert: Fahrt ist nicht aktiv.")
        return

    danger = parse_usb_payload(payload)
    LAST_LOCAL_DANGER_TYPE = str(danger.get("type", "unknown"))
    LAST_LOCAL_DANGER_TIME = now

    title_map = {
        "pothole": "Schlagloch",
        "critical_overtaking": "Überholen",
        "hard_braking": "Bremsung",
        "air_quality": "Feinstaub",
        "loose_gravel": "Rutschgefahr",
        "dooring_zone": "Autotür",
        "construction": "Baustelle",
        "black_ice": "Glätte",
        "tram_tracks": "Schienen",
        "unknown": "Gefahr",
    }
    title = title_map.get(danger["type"], "Gefahr")

    write_event(danger, "ESP32 USB")
    android_notification(
        "BikeNET Warnung",
        f"Achtung: {title} in der Nähe.",
    )

    if sio.connected and bool(state.get("share_warnings", True)):
        try:
            sio.emit("gefahr_melden", danger)
            print("[SERVICE] USB-Warnung an Server gesendet:", danger)
        except Exception as exc:
            print("[SERVICE] Warnung konnte nicht gesendet werden:", exc)


def open_usb_serial():
    """Öffnet das erste von usb-serial-for-android unterstützte serielle USB-Gerät."""
    global SERIAL_PORT, USB_CONNECTION

    from jnius import autoclass

    context = get_context()
    Context = autoclass("android.content.Context")
    UsbSerialProber = autoclass(
        "com.hoho.android.usbserial.driver.UsbSerialProber"
    )
    UsbSerialPort = autoclass(
        "com.hoho.android.usbserial.driver.UsbSerialPort"
    )

    manager = context.getSystemService(Context.USB_SERVICE)
    drivers = UsbSerialProber.getDefaultProber().findAllDrivers(manager)

    if drivers is None or drivers.size() == 0:
        write_usb_status(False, "USB: ESP32 fehlt")
        return False

    for index in range(drivers.size()):
        driver = drivers.get(index)
        device = driver.getDevice()

        if not manager.hasPermission(device):
            write_usb_status(False, "USB: Freigabe fehlt")
            continue

        connection = manager.openDevice(device)
        if connection is None:
            continue

        try:
            ports = driver.getPorts()
            if ports is None or ports.size() == 0:
                connection.close()
                continue

            port = ports.get(0)
            port.open(connection)
            port.setParameters(
                int(USB_BAUDRATE),
                8,
                UsbSerialPort.STOPBITS_1,
                UsbSerialPort.PARITY_NONE,
            )

            SERIAL_PORT = port
            USB_CONNECTION = connection
            product = "ESP32"
            try:
                product_name = device.getProductName()
                if product_name:
                    product = str(product_name)
            except Exception:
                pass

            write_usb_status(True, "USB: verbunden", product)
            print(
                "[SERVICE] USB-Port geöffnet:",
                product,
                "Baudrate",
                USB_BAUDRATE,
            )
            return True

        except Exception:
            try:
                connection.close()
            except Exception:
                pass
            raise

    return False


def close_usb_serial():
    global SERIAL_PORT, USB_CONNECTION

    try:
        if SERIAL_PORT is not None:
            SERIAL_PORT.close()
    except Exception:
        pass

    try:
        if USB_CONNECTION is not None:
            USB_CONNECTION.close()
    except Exception:
        pass

    SERIAL_PORT = None
    USB_CONNECTION = None


def send_position():
    state = read_ride_state()
    if not bool(state.get("ride_active", False)) or not sio.connected:
        return

    data = {
        "bike_id": str(state.get("bike_id", BIKE_ID)),
        "lat": float(state.get("lat", LAT)),
        "lon": float(state.get("lon", LON)),
        "visible": True,
        "share_warnings": bool(state.get("share_warnings", True)),
    }
    try:
        sio.emit("bike_position", data)
    except Exception as exc:
        print("[SERVICE] Position konnte nicht gesendet werden:", exc)


def socket_worker():
    while True:
        try:
            if not sio.connected:
                try:
                    state = read_ride_state()
                    auth_bike_id = str(state.get("bike_id", BIKE_ID))
                    sio.connect(
                        SERVER_URL,
                        auth={
                            "token": APP_TOKEN,
                            "bike_id": auth_bike_id,
                        },
                        headers={"ngrok-skip-browser-warning": "true"},
                        transports=["polling"],
                        wait_timeout=15,
                    )
                except Exception as exc:
                    print("[SERVICE] Server-Verbindung fehlgeschlagen:", exc)
                    time.sleep(5)
                    continue

            send_position()
            time.sleep(3)

        except Exception as exc:
            print("[SERVICE] Socket-Worker Fehler:", exc)
            time.sleep(5)


def service_foreground_autorestart():
    try:
        from jnius import autoclass

        PythonService = autoclass("org.kivy.android.PythonService")
        PythonService.mService.setAutoRestartService(True)
    except Exception as exc:
        print("[SERVICE] Auto-Restart nicht gesetzt:", exc)


load_argument()
service_foreground_autorestart()
write_usb_status(False, "USB: wird gesucht")

sio = socketio.Client(
    reconnection=True,
    reconnection_attempts=0,
    reconnection_delay=2,
)


@sio.event
def connect():
    print("[SERVICE] Mit BikeNET-Server verbunden.")
    send_position()


@sio.event
def connect_error(data):
    print("[SERVICE] Socket.IO connect_error:", data)


@sio.event
def disconnect():
    print("[SERVICE] Server-Verbindung getrennt.")


@sio.on("neue_warnung_empfangen")
def on_server_warning(data):
    global LAST_LOCAL_DANGER_TYPE, LAST_LOCAL_DANGER_TIME

    try:
        state = read_ride_state()
        if not bool(state.get("ride_active", False)):
            return

        danger = normalize_danger(data, use_own_position=False)

        sender = ""
        if isinstance(data, dict):
            sender = str(
                data.get("bike_id")
                or data.get("source_bike_id")
                or data.get("reported_by")
                or ""
            )

        if sender and sender == str(state.get("bike_id", BIKE_ID)):
            return

        # Rückübertragung der zuvor lokal gesendeten USB-Warnung unterdrücken.
        if (
            danger.get("type") == LAST_LOCAL_DANGER_TYPE
            and time.time() - LAST_LOCAL_DANGER_TIME < 5.0
        ):
            return

        title_map = {
            "pothole": "Schlagloch",
            "critical_overtaking": "Überholen",
            "hard_braking": "Bremsung",
            "air_quality": "Feinstaub",
            "loose_gravel": "Rutschgefahr",
            "dooring_zone": "Autotür",
            "construction": "Baustelle",
            "black_ice": "Glätte",
            "tram_tracks": "Schienen",
            "unknown": "Gefahr",
        }
        title = title_map.get(danger.get("type", "unknown"), "Gefahr")

        write_event(danger, "Server")
        android_notification(
            "BikeNET Warnung",
            f"Achtung: {title} in der Nähe.",
        )

    except Exception as exc:
        print("[SERVICE] Server-Warnung Fehler:", exc)


threading.Thread(target=socket_worker, daemon=True).start()

line_buffer = bytearray()
last_open_attempt = 0.0

while True:
    try:
        if SERIAL_PORT is None:
            if time.time() - last_open_attempt >= 2.0:
                last_open_attempt = time.time()
                try:
                    open_usb_serial()
                except Exception as exc:
                    print("[SERVICE] USB konnte nicht geöffnet werden:", exc)
                    close_usb_serial()
                    write_usb_status(False, "USB: Verbindungsfehler", str(exc))
            time.sleep(0.2)
            continue

        # PyJNIus überträgt Änderungen an bytearray-Parametern zurück nach Python.
        read_buffer = bytearray(1024)
        count = int(SERIAL_PORT.read(read_buffer, 250, pass_by_reference=True))

        if count <= 0:
            continue

        line_buffer.extend(read_buffer[:count])

        while b"\n" in line_buffer:
            raw_line, _, remaining = line_buffer.partition(b"\n")
            line_buffer = bytearray(remaining)
            line = raw_line.decode("utf-8", errors="ignore").strip("\r ")
            if line:
                print("[USB RX]", line)
                process_usb_line(line)

        if len(line_buffer) > 8192:
            line_buffer.clear()

    except Exception as exc:
        print("[SERVICE] USB-Lesefehler:", exc)
        close_usb_serial()
        line_buffer.clear()
        write_usb_status(False, "USB: getrennt", str(exc))
        time.sleep(1)
