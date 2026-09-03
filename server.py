from flask import Flask, jsonify, render_template_string, request
from flask_socketio import SocketIO
import time
import threading
import math
import json
import os


app = Flask(__name__)
app.config["SECRET_KEY"] = "bikenet-secret"

# Gemeinsames Demonstrations-Token für den Prototyp.
# In einem Produktivsystem sollten gerätespezifische Tokens verwendet werden.
VALID_APP_TOKEN = "bikenet-demo-token-2026"

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading"
)

bikes = {}
warnings = []
clients = {}
danger_clusters = []
delivered_alerts = {}

state_lock = threading.Lock()
warning_counter = 0
cluster_counter = 0

WARNING_RADIUS_M = 50
CONFIRMATION_COUNT = 3
BIKE_TIMEOUT_SECONDS = 40
DELIVERY_COOLDOWN_SECONDS = 120

DEFAULT_DORTMUND_LAT = 51.5136
DEFAULT_DORTMUND_LON = 7.4653

ENABLE_SMART_CITY_MEMORY = True
DANGERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dangers.json")


def current_time_text():
    return time.strftime("%H:%M:%S")


def normalize_danger_type(danger_type):
    value = str(danger_type).strip().lower()

    mapping = {
        "fahrbahn": "pothole",
        "schlagloch": "pothole",
        "pothole": "pothole",

        "ueberholen": "critical_overtaking",
        "überholen": "critical_overtaking",
        "critical_overtaking": "critical_overtaking",
        "abstand": "critical_overtaking",
        "auto zu nah": "critical_overtaking",

        "bewegung": "hard_braking",
        "bremsung": "hard_braking",
        "bremsen": "hard_braking",
        "stark gebremst": "hard_braking",
        "hard_braking": "hard_braking",

        "feinstaub": "air_quality",
        "luft": "air_quality",
        "air_quality": "air_quality",

        "rollsplitt": "loose_gravel",
        "rutschgefahr": "loose_gravel",
        "loose_gravel": "loose_gravel",

        "dooring": "dooring_zone",
        "autotür": "dooring_zone",
        "autotuer": "dooring_zone",
        "dooring_zone": "dooring_zone",

        "baustelle": "construction",
        "construction": "construction",

        "glätte": "black_ice",
        "glaette": "black_ice",
        "glatteis": "black_ice",
        "black_ice": "black_ice",

        "schienen": "tram_tracks",
        "tram": "tram_tracks",
        "tram_tracks": "tram_tracks",
    }

    return mapping.get(value, "unknown")


def danger_name(danger_type):
    danger_type = normalize_danger_type(danger_type)

    names = {
        "pothole": "Schlagloch",
        "critical_overtaking": "Überholen",
        "hard_braking": "Bremsung",
        "air_quality": "Feinstaub",
        "loose_gravel": "Rutschgefahr",
        "dooring_zone": "Autotür",
        "construction": "Baustelle",
        "black_ice": "Glätte",
        "tram_tracks": "Schienen",
        "unknown": "Gefahr"
    }

    return names.get(danger_type, "Gefahr")


def source_display_name(source):
    source = str(source)

    names = {
        "esp32_usb": "BikeNET ESP32-Sensor",
        "esp32_usb_otg": "BikeNET ESP32-Sensor",
        "server_dashboard": "Server-Test",
        "Smart-City-Gedächtnis": "Smart-City-Gedächtnis",
        "android_app": "BikeNET-App",
        "android_service": "BikeNET-Hintergrunddienst",
        "local_detection": "Lokale Erkennung",
        "server_confirmed": "BikeNET-Server"
    }

    return names.get(source, source)


def warning_popup_text(danger_type):
    danger_type = normalize_danger_type(danger_type)

    texts = {
        "pothole": "Achtung: Schlagloch erkannt. Bitte vorsichtig fahren.",
        "critical_overtaking": "Achtung: Kritisches Überholen erkannt. Bitte Abstand beachten.",
        "hard_braking": "Achtung: Starke Bremsung erkannt. Bitte vorsichtig fahren.",
        "air_quality": "Hinweis: Schlechte Luftqualität erkannt.",
        "loose_gravel": "Achtung: Rutschgefahr erkannt. Bitte vorsichtig fahren.",
        "dooring_zone": "Achtung: Dooring-Gefahr erkannt. Bitte Abstand zu parkenden Autos halten.",
        "construction": "Achtung: Baustelle oder Engstelle erkannt.",
        "black_ice": "Achtung: Glätte erkannt. Bitte langsam fahren.",
        "tram_tracks": "Achtung: Gefährliche Schienen erkannt.",
        "unknown": "Achtung: Gefahr erkannt. Bitte vorsichtig fahren."
    }

    return texts.get(danger_type, texts["unknown"])


def distance_meters(lat1, lon1, lat2, lon2):
    r = 6371000

    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return r * c


def is_default_dortmund_position(lat, lon):
    return (
        abs(float(lat) - DEFAULT_DORTMUND_LAT) < 0.00005
        and abs(float(lon) - DEFAULT_DORTMUND_LON) < 0.00005
    )


def active_bike_list():
    now = time.time()
    result = []

    for bike_id, bike in list(bikes.items()):
        if now - bike.get("last_seen_timestamp", 0) > BIKE_TIMEOUT_SECONDS:
            del bikes[bike_id]
            continue

        result.append(bike)

    return result


def find_nearby_bikes(warning_lat, warning_lon, exclude_sid=None):
    receivers = []

    for bike_id, bike in bikes.items():
        bike_sid = bike.get("sid")

        if not bike_sid:
            continue

        if exclude_sid is not None and bike_sid == exclude_sid:
            continue

        bike_lat = float(bike.get("lat", 0))
        bike_lon = float(bike.get("lon", 0))

        distance = distance_meters(
            bike_lat,
            bike_lon,
            warning_lat,
            warning_lon
        )

        if distance <= WARNING_RADIUS_M:
            receivers.append({
                "sid": bike_sid,
                "bike_id": bike_id,
                "distance": distance
            })

    return receivers


def find_nearby_cluster(danger_type, lat, lon):
    best_cluster = None
    best_distance = None

    for cluster in danger_clusters:
        if cluster.get("type") != danger_type:
            continue

        distance = distance_meters(
            float(cluster.get("lat", 0)),
            float(cluster.get("lon", 0)),
            lat,
            lon
        )

        if distance <= WARNING_RADIUS_M:
            if best_distance is None or distance < best_distance:
                best_cluster = cluster
                best_distance = distance

    return best_cluster


def get_position_for_warning(data):
    source = str(data.get("source", "")).lower()
    bike_id = data.get("bike_id")
    lat_value = data.get("lat")
    lon_value = data.get("lon")

    if lat_value is not None and lon_value is not None:
        lat = float(lat_value)
        lon = float(lon_value)

        if source.startswith("esp32") and is_default_dortmund_position(lat, lon):
            if bike_id in bikes:
                bike = bikes[bike_id]
                return float(bike["lat"]), float(bike["lon"]), bike_id

            bike_list = active_bike_list()
            if len(bike_list) == 1:
                bike = bike_list[0]
                return float(bike["lat"]), float(bike["lon"]), bike["bike_id"]

        return lat, lon, bike_id

    if bike_id in bikes:
        bike = bikes[bike_id]
        return float(bike["lat"]), float(bike["lon"]), bike_id

    bike_list = active_bike_list()
    if len(bike_list) == 1:
        bike = bike_list[0]
        return float(bike["lat"]), float(bike["lon"]), bike["bike_id"]

    return None, None, bike_id


def cluster_to_warning_payload(cluster):
    return {
        "id": f"cluster_{cluster['cluster_id']}",
        "cluster_id": cluster["cluster_id"],
        "type": cluster["type"],
        "type_name": cluster["type_name"],
        "message": warning_popup_text(cluster["type"]),
        "lat": cluster["lat"],
        "lon": cluster["lon"],
        "source": "server_confirmed",
        "time": current_time_text(),
        "timestamp": time.time(),
        "confirmed": True,
        "count": cluster["count"]
    }


def detection_to_local_payload(warning):
    return {
        "id": f"local_{warning['id']}",
        "cluster_id": warning["cluster_id"],
        "type": warning["type"],
        "type_name": warning["type_name"],
        "message": warning_popup_text(warning["type"]),
        "lat": warning["lat"],
        "lon": warning["lon"],
        "source": "local_detection",
        "time": warning["time"],
        "timestamp": warning["timestamp"],
        "confirmed": warning["confirmed"],
        "count": warning["cluster_count"]
    }


def delivery_allowed(bike_id, alert_id):
    now = time.time()
    key = f"{bike_id}|{alert_id}"
    last_time = delivered_alerts.get(key, 0)

    if now - last_time < DELIVERY_COOLDOWN_SECONDS:
        return False

    delivered_alerts[key] = now
    return True


def reporter_id_for_warning(bike_id, source):
    if bike_id:
        return str(bike_id)

    source_text = str(source).strip()
    if source_text:
        return source_text

    return "unbekannt"


def register_warning_detection(data):
    global warning_counter, cluster_counter

    warning_counter += 1

    danger_type = normalize_danger_type(data.get("type", "unknown"))
    type_name = danger_name(danger_type)
    lat, lon, bike_id = get_position_for_warning(data)

    if lat is None or lon is None:
        raise ValueError("Keine gültige Position für Warnung gefunden.")

    message = data.get("message", f"{type_name} erkannt.")
    source = data.get("source", "unbekannt")

    if str(source).lower().startswith("esp32"):
        bike_list = active_bike_list()

        if not bike_id:
            if len(bike_list) == 1:
                bike_id = bike_list[0]["bike_id"]
                print(f"[SERVER] ESP32-Warnung wird aktivem Fahrrad zugeordnet: {bike_id}")
            else:
                bike_id = "esp32_ble_sensor"
                print("[SERVER] ESP32-Warnung ohne bike_id akzeptiert.")

        elif bike_id not in bikes and len(bike_list) == 1:
            old_bike_id = bike_id
            bike_id = bike_list[0]["bike_id"]
            print(
                f"[SERVER] ESP32-Warnung von {old_bike_id} "
                f"wird aktivem Fahrrad zugeordnet: {bike_id}"
            )

        if bike_id in bikes:
            if not bikes[bike_id].get("share_warnings", True):
                raise ValueError(
                    f"ESP32-Warnung abgelehnt: Warnungen teilen ist für {bike_id} deaktiviert."
                )
        else:
            print(f"[SERVER] ESP32-Warnung akzeptiert, obwohl {bike_id} nicht aktiv registriert ist.")

    cluster = find_nearby_cluster(danger_type, lat, lon)

    if cluster is None:
        cluster_counter += 1
        cluster = {
            "cluster_id": cluster_counter,
            "type": danger_type,
            "type_name": type_name,
            "message": message,
            "lat": lat,
            "lon": lon,
            "count": 0,
            "confirmed": False,
            "status": "unbestätigt",
            "first_seen": current_time_text(),
            "last_seen": current_time_text(),
            "first_timestamp": time.time(),
            "last_timestamp": time.time(),
            "sources": set(),
            "reporters": set(),
            "detections": 0,
            "confirmed_at": ""
        }
        danger_clusters.append(cluster)

    was_confirmed = cluster.get("confirmed", False)

    if "reporters" not in cluster:
        cluster["reporters"] = set()

    if "detections" not in cluster:
        cluster["detections"] = int(cluster.get("count", 0))

    reporter_id = reporter_id_for_warning(bike_id, source)

    old_detections = int(cluster.get("detections", 0))
    new_detections = old_detections + 1

    cluster["lat"] = ((float(cluster["lat"]) * old_detections) + lat) / new_detections
    cluster["lon"] = ((float(cluster["lon"]) * old_detections) + lon) / new_detections
    cluster["detections"] = new_detections
    cluster["reporters"].add(reporter_id)
    cluster["count"] = len(cluster["reporters"])
    cluster["last_seen"] = current_time_text()
    cluster["last_timestamp"] = time.time()
    cluster["message"] = message
    cluster["sources"].add(source)

    source_text = str(source).lower()

    # ESP32-Sensoren sind technische Sensormeldungen.
    # Für die Demo werden sie sofort bestätigt, ohne 3 verschiedene Fahrräder.
    if source_text.startswith("esp32"):
        cluster["confirmed"] = True
        cluster["status"] = "bestätigt"

        if not was_confirmed:
            cluster["confirmed_at"] = current_time_text()

    elif cluster["count"] >= CONFIRMATION_COUNT:
        cluster["confirmed"] = True
        cluster["status"] = "bestätigt"

        if not was_confirmed:
            cluster["confirmed_at"] = current_time_text()

    warning = {
        "id": warning_counter,
        "cluster_id": cluster["cluster_id"],
        "type": danger_type,
        "type_name": type_name,
        "message": message,
        "lat": lat,
        "lon": lon,
        "source": source,
        "bike_id": bike_id or "",
        "time": current_time_text(),
        "timestamp": time.time(),
        "cluster_count": cluster["count"],
        "detection_count": cluster.get("detections", cluster["count"]),
        "confirmed": cluster["confirmed"],
        "status": "bestätigt" if cluster["confirmed"] else "unbestätigt"
    }

    warnings.append(warning)

    if len(warnings) > 200:
        del warnings[0]

    if len(danger_clusters) > 200:
        del danger_clusters[0]

    save_dangers_to_file()

    return warning, cluster


def prepare_confirmed_cluster_alerts(cluster, exclude_sid=None):
    if not cluster.get("confirmed"):
        return []

    payload = cluster_to_warning_payload(cluster)
    receivers = find_nearby_bikes(cluster["lat"], cluster["lon"], exclude_sid=exclude_sid)
    prepared = []

    for receiver in receivers:
        if delivery_allowed(receiver["bike_id"], payload["id"]):
            prepared.append((payload, receiver))

    return prepared


def prepare_local_detection_alert(warning, bike_id, exclude_sid=None):
    if not bike_id:
        return []

    bike = bikes.get(bike_id)

    if not bike:
        return []

    bike_sid = bike.get("sid")

    if not bike_sid:
        return []

    if exclude_sid is not None and bike_sid == exclude_sid:
        return []

    payload = detection_to_local_payload(warning)

    if not delivery_allowed(bike_id, payload["id"]):
        return []

    return [(payload, {
        "sid": bike_sid,
        "bike_id": bike_id,
        "distance": 0.0
    })]


def prepare_confirmed_alerts_for_bike(bike):
    prepared = []
    bike_id = bike.get("bike_id")
    bike_sid = bike.get("sid")

    if not bike_id or not bike_sid:
        return prepared

    bike_lat = float(bike.get("lat", 0))
    bike_lon = float(bike.get("lon", 0))

    for cluster in danger_clusters:
        if not cluster.get("confirmed"):
            continue

        distance = distance_meters(
            bike_lat,
            bike_lon,
            float(cluster["lat"]),
            float(cluster["lon"])
        )

        if distance <= WARNING_RADIUS_M:
            payload = cluster_to_warning_payload(cluster)

            if delivery_allowed(bike_id, payload["id"]):
                prepared.append((payload, {
                    "sid": bike_sid,
                    "bike_id": bike_id,
                    "distance": distance
                }))

    return prepared


def emit_prepared_alerts(prepared_alerts):
    """Sendet jede Warnung einmalig an den vorgesehenen Client im Warnbereich."""
    if not prepared_alerts:
        return

    sent = set()

    for payload, receiver in prepared_alerts:
        sid = receiver.get("sid")
        alert_id = str(payload.get("id", ""))

        if not sid:
            continue

        key = (alert_id, sid)
        if key in sent:
            continue
        sent.add(key)

        try:
            socketio.emit(
                "neue_warnung_empfangen",
                payload,
                room=sid
            )
            print(
                f"[SERVER] Warnung an {receiver.get('bike_id', 'unbekannt')} gesendet "
                f"Entfernung: {float(receiver.get('distance', 0.0)):.1f} m"
            )
        except Exception as e:
            print(f"[SERVER] Direktwarnung Fehler: {e}")


def emit_bikes_update():
    bike_list = active_bike_list()
    socketio.emit("bikes_update", bike_list)


def cluster_to_json_dict(cluster):
    return {
        "cluster_id": cluster.get("cluster_id"),
        "type": cluster.get("type"),
        "type_name": cluster.get("type_name"),
        "message": cluster.get("message"),
        "lat": float(cluster.get("lat", 0)),
        "lon": float(cluster.get("lon", 0)),
        "count": int(cluster.get("count", 0)),
        "detections": int(cluster.get("detections", cluster.get("count", 0))),
        "confirmed": bool(cluster.get("confirmed", False)),
        "status": cluster.get("status", "unbestätigt"),
        "first_seen": cluster.get("first_seen", ""),
        "last_seen": cluster.get("last_seen", ""),
        "first_timestamp": float(cluster.get("first_timestamp", time.time())),
        "last_timestamp": float(cluster.get("last_timestamp", time.time())),
        "confirmed_at": cluster.get("confirmed_at", ""),
        "sources": sorted(list(cluster.get("sources", set()))),
        "reporters": sorted(list(cluster.get("reporters", set()))),
    }


def json_dict_to_cluster(item):
    cluster_id = int(item.get("cluster_id", 0))
    danger_type = normalize_danger_type(item.get("type", "unknown"))

    reporters = set(item.get("reporters", []))
    sources = set(item.get("sources", []))

    count = int(item.get("count", len(reporters)))
    if reporters:
        count = len(reporters)

    confirmed = bool(item.get("confirmed", count >= CONFIRMATION_COUNT))

    return {
        "cluster_id": cluster_id,
        "type": danger_type,
        "type_name": item.get("type_name", danger_name(danger_type)),
        "message": item.get("message", f"{danger_name(danger_type)} erkannt."),
        "lat": float(item.get("lat", DEFAULT_DORTMUND_LAT)),
        "lon": float(item.get("lon", DEFAULT_DORTMUND_LON)),
        "count": count,
        "detections": int(item.get("detections", count)),
        "confirmed": confirmed,
        "status": "bestätigt" if confirmed else "unbestätigt",
        "first_seen": item.get("first_seen", current_time_text()),
        "last_seen": item.get("last_seen", current_time_text()),
        "first_timestamp": float(item.get("first_timestamp", time.time())),
        "last_timestamp": float(item.get("last_timestamp", time.time())),
        "sources": sources,
        "reporters": reporters,
        "confirmed_at": item.get("confirmed_at", current_time_text() if confirmed else "")
    }


def save_dangers_to_file():
    try:
        data = [cluster_to_json_dict(cluster) for cluster in danger_clusters]

        with open(DANGERS_FILE, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)

        print(f"[DATEI] {len(data)} Gefahrenbereiche in dangers.json gespeichert.")

    except Exception as e:
        print(f"[DATEI] Gefahren konnten nicht gespeichert werden: {e}")


def load_dangers_from_file():
    global cluster_counter

    if not os.path.exists(DANGERS_FILE):
        return False

    try:
        with open(DANGERS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            print("[DATEI] dangers.json hat kein gültiges Format.")
            return False

        danger_clusters.clear()
        highest_id = 0

        for item in data:
            cluster = json_dict_to_cluster(item)
            danger_clusters.append(cluster)
            highest_id = max(highest_id, int(cluster.get("cluster_id", 0)))

        cluster_counter = highest_id
        print(f"[DATEI] {len(danger_clusters)} Gefahrenbereiche aus dangers.json geladen.")
        return True

    except Exception as e:
        print(f"[DATEI] Gefahren konnten nicht geladen werden: {e}")
        return False

def dashboard_clusters():
    result = []

    for cluster in danger_clusters:
        sources = cluster.get("sources", set())

        result.append({
            "cluster_id": cluster["cluster_id"],
            "type": cluster["type"],
            "type_name": cluster["type_name"],
            "message": cluster["message"],
            "lat": cluster["lat"],
            "lon": cluster["lon"],
            "count": cluster["count"],
            "detections": cluster.get("detections", cluster["count"]),
            "reporters": ", ".join(sorted(list(cluster.get("reporters", set())))),
            "confirmed": cluster["confirmed"],
            "status": "bestätigt" if cluster["confirmed"] else "unbestätigt",
            "first_seen": cluster["first_seen"],
            "last_seen": cluster["last_seen"],
            "confirmed_at": cluster.get("confirmed_at", ""),
            "sources": ", ".join(source_display_name(s) for s in sorted(list(sources)))
        })

    return result


def load_demo_dortmund_warnings():
    global cluster_counter

    demo_dangers = [
    {
        "type": "pothole",
        "message": "Schlagloch im Bereich FH Dortmund",
        "lat": 51.49120,
        "lon": 7.42400,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Kritischer Überholbereich nahe FH Dortmund",
        "lat": 51.49095,
        "lon": 7.42644,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "loose_gravel",
        "message": "Rollsplitt / Rutschgefahr nahe Universität",
        "lat": 51.49330,
        "lon": 7.42620,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Mehrere starke Bremsvorgänge im Bereich TU Dortmund",
        "lat": 51.49270,
        "lon": 7.41460,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle / Engstelle bei der TU Dortmund",
        "lat": 51.49170,
        "lon": 7.41810,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Dorstfeld",
        "lat": 51.51100,
        "lon": 7.42390,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "dooring_zone",
        "message": "Dooring-Gefahr durch parkende Autos in Dorstfeld",
        "lat": 51.50880,
        "lon": 7.43150,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Enger Überholbereich im Unionviertel",
        "lat": 51.51260,
        "lon": 7.44550,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "tram_tracks",
        "message": "Gefährliche Schienenkante im Unionviertel",
        "lat": 51.51120,
        "lon": 7.44880,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Starke Bremsvorgänge im Kreuzviertel",
        "lat": 51.50080,
        "lon": 7.45150,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "dooring_zone",
        "message": "Dooring-Gefahr im Kreuzviertel",
        "lat": 51.50240,
        "lon": 7.45520,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch nahe Sonnenstraße",
        "lat": 51.50650,
        "lon": 7.45230,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle / Engstelle nahe Klinikum Dortmund",
        "lat": 51.50510,
        "lon": 7.45810,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Kritischer Überholbereich Richtung Innenstadt",
        "lat": 51.51150,
        "lon": 7.46000,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch nahe Kampstraße",
        "lat": 51.51400,
        "lon": 7.46210,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "tram_tracks",
        "message": "Gefährliche Schienenkante an der Kampstraße",
        "lat": 51.51430,
        "lon": 7.46410,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Enger Überholbereich nahe Alter Markt",
        "lat": 51.51330,
        "lon": 7.46660,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Mehrere Bremsvorgänge nahe Reinoldikirche",
        "lat": 51.51440,
        "lon": 7.46670,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle im Bereich Hauptbahnhof",
        "lat": 51.51790,
        "lon": 7.45930,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Enger Überholbereich Richtung Hauptbahnhof",
        "lat": 51.51600,
        "lon": 7.45780,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch nahe Dortmunder U",
        "lat": 51.51390,
        "lon": 7.45260,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "loose_gravel",
        "message": "Rollsplitt nahe Stadtgarten",
        "lat": 51.51020,
        "lon": 7.46360,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Kritischer Überholbereich in der Nordstadt",
        "lat": 51.52810,
        "lon": 7.46300,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in der Nordstadt",
        "lat": 51.53120,
        "lon": 7.46590,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "dooring_zone",
        "message": "Dooring-Gefahr durch parkende Autos in der Nordstadt",
        "lat": 51.52680,
        "lon": 7.45940,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle im Hafenbereich",
        "lat": 51.53050,
        "lon": 7.44380,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Mehrere starke Bremsvorgänge am Hafen",
        "lat": 51.53320,
        "lon": 7.43950,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Kritischer Überholbereich am Borsigplatz",
        "lat": 51.52610,
        "lon": 7.48260,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch nahe Borsigplatz",
        "lat": 51.52480,
        "lon": 7.48020,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "loose_gravel",
        "message": "Rutschgefahr nahe Westfalenpark",
        "lat": 51.49650,
        "lon": 7.47690,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Starke Bremsvorgänge nahe Westfalenhallen",
        "lat": 51.49680,
        "lon": 7.45530,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Enger Überholbereich nahe Signal Iduna Park",
        "lat": 51.49260,
        "lon": 7.45190,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "tram_tracks",
        "message": "Gefährliche Schienenkante in Hörde",
        "lat": 51.48930,
        "lon": 7.50020,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Hörde",
        "lat": 51.48780,
        "lon": 7.49750,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "loose_gravel",
        "message": "Rollsplitt am Phoenix See",
        "lat": 51.49080,
        "lon": 7.51250,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Kritischer Überholbereich am Phoenix See",
        "lat": 51.49300,
        "lon": 7.50990,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle im Bereich Phoenix West",
        "lat": 51.48800,
        "lon": 7.48530,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "dooring_zone",
        "message": "Dooring-Gefahr in Hombruch",
        "lat": 51.47780,
        "lon": 7.43810,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Mehrere Bremsvorgänge in Hombruch",
        "lat": 51.48030,
        "lon": 7.44120,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Barop",
        "lat": 51.47990,
        "lon": 7.41840,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Enger Überholbereich in Aplerbeck",
        "lat": 51.48980,
        "lon": 7.55450,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Aplerbeck",
        "lat": 51.49150,
        "lon": 7.55720,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle in Brackel",
        "lat": 51.51860,
        "lon": 7.54840,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Starke Bremsvorgänge in Brackel",
        "lat": 51.52080,
        "lon": 7.54510,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Asseln",
        "lat": 51.52850,
        "lon": 7.59120,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Kritischer Überholbereich in Wickede",
        "lat": 51.53520,
        "lon": 7.62330,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "black_ice",
        "message": "Glättegefahr in Scharnhorst",
        "lat": 51.55010,
        "lon": 7.52280,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle in Scharnhorst",
        "lat": 51.55240,
        "lon": 7.51930,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "hard_braking",
        "message": "Mehrere starke Bremsvorgänge in Eving",
        "lat": 51.55450,
        "lon": 7.46240,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Eving",
        "lat": 51.55710,
        "lon": 7.45920,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "construction",
        "message": "Baustelle in Mengede",
        "lat": 51.57050,
        "lon": 7.37460,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "critical_overtaking",
        "message": "Enger Überholbereich in Mengede",
        "lat": 51.56840,
        "lon": 7.37820,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "loose_gravel",
        "message": "Rollsplitt in Lütgendortmund",
        "lat": 51.50020,
        "lon": 7.33850,
        "source": "Smart-City-Gedächtnis"
    },
    {
        "type": "pothole",
        "message": "Schlagloch in Lütgendortmund",
        "lat": 51.50260,
        "lon": 7.34210,
        "source": "Smart-City-Gedächtnis"
    }
    ]

    with state_lock:
        already_loaded = any(
            "Smart-City-Gedächtnis" in cluster.get("sources", set())
            for cluster in danger_clusters
        )

        if already_loaded:
            print("[DEMO] Dortmund-Gefahren sind bereits geladen.")
            return

        for danger in demo_dangers:
            danger_type = normalize_danger_type(danger["type"])
            type_name = danger_name(danger_type)

            cluster_counter += 1

            cluster = {
                "cluster_id": cluster_counter,
                "type": danger_type,
                "type_name": type_name,
                "message": danger["message"],
                "lat": danger["lat"],
                "lon": danger["lon"],
                "count": CONFIRMATION_COUNT,
                "confirmed": True,
                "status": "bestätigt",
                "first_seen": current_time_text(),
                "last_seen": current_time_text(),
                "first_timestamp": time.time(),
                "last_timestamp": time.time(),
                "sources": {danger["source"]},
                "reporters": {"bike_sim_01", "bike_sim_02", "bike_sim_03"},
                "detections": CONFIRMATION_COUNT,
                "confirmed_at": current_time_text()
            }

            danger_clusters.append(cluster)

            print(
                f"[DEMO] Dortmund-Gefahr geladen: "
                f"#{cluster['cluster_id']} {cluster['type_name']} "
                f"bei {cluster['lat']:.5f}, {cluster['lon']:.5f}"
            )

        save_dangers_to_file()

    print(
        f"[DEMO] {len(demo_dangers)} bestätigte Dortmund-Gefahren "
        f"wurden im Smart-City-Gedächtnis gespeichert."
    )


def ensure_smart_city_memory_loaded():
    if danger_clusters:
        return

    if load_dangers_from_file():
        return

    if ENABLE_SMART_CITY_MEMORY:
        load_demo_dortmund_warnings()


DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <title>BikeNET Server</title>
    <style>
        body {
            margin: 0;
            font-family: Arial, sans-serif;
            background: #f3f5f4;
            color: #1d1d1d;
        }

        header {
            background: white;
            padding: 24px;
            text-align: center;
            border-bottom: 1px solid #e5e5e5;
        }

        header h1 {
            margin: 0;
            font-size: 32px;
        }

        header p {
            margin: 6px 0 0;
            color: #666;
        }

        .container {
            max-width: 1250px;
            margin: 24px auto;
            padding: 0 18px;
        }

        .grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 14px;
            margin-bottom: 20px;
        }

        .card {
            background: white;
            border-radius: 18px;
            padding: 18px;
            box-shadow: 0 4px 18px rgba(0,0,0,0.06);
        }

        .card h2 {
            margin: 0;
            font-size: 14px;
            color: #555;
        }

        .value {
            margin-top: 10px;
            font-size: 30px;
            font-weight: bold;
        }

        .small-value {
            margin-top: 10px;
            font-size: 21px;
            font-weight: bold;
        }

        .green { color: #007a28; }
        .orange { color: #f27a10; }
        .red { color: #e90000; }
        .blue { color: #1673d1; }
        .gray { color: #5e6975; }

        .section-title {
            margin: 28px 0 12px;
            font-size: 22px;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 18px;
            overflow: hidden;
            box-shadow: 0 4px 18px rgba(0,0,0,0.06);
        }

        th {
            background: #f27a10;
            color: white;
            padding: 12px;
            text-align: left;
            font-size: 14px;
        }

        td {
            padding: 11px 12px;
            border-bottom: 1px solid #eeeeee;
            font-size: 14px;
        }

        tr:last-child td { border-bottom: none; }

        .badge {
            display: inline-block;
            padding: 5px 9px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: bold;
            background: #ffe7d2;
            color: #d85f00;
        }

        .badge-green {
            display: inline-block;
            padding: 5px 9px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: bold;
            background: #dcf6df;
            color: #007a28;
        }

        .badge-gray {
            display: inline-block;
            padding: 5px 9px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: bold;
            background: #eceff1;
            color: #4f5b66;
        }

        .actions {
            display: flex;
            gap: 10px;
            margin: 18px 0;
            flex-wrap: wrap;
        }

        button {
            border: none;
            border-radius: 12px;
            padding: 12px 18px;
            min-width: 190px;
            min-height: 48px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-weight: bold;
            font-size: 14px;
            line-height: 1.2;
            color: #ffffff;
            cursor: pointer;
            background: #f27a10;
            white-space: nowrap;
        }

        button.blue {
            background: #1673d1;
            color: #ffffff;
        }

        button.gray-button {
            background: #5e6975;
            color: #ffffff;
        }

        button.red-button {
            background: #e90000;
            color: #ffffff;
        }

        .hint {
            color: #666;
            font-size: 13px;
            margin-top: 8px;
        }

        .footer {
            text-align: center;
            margin: 28px 0;
            color: #777;
            font-size: 13px;
        }

        @media (max-width: 1000px) {
            .grid { grid-template-columns: repeat(2, 1fr); }
        }
    </style>
</head>
<body>
<header>
    <h1>BikeNET Server</h1>
    <p>Finale Entscheidungsstelle für Fahrräder, Positionen, Datenschutz-Freigabe und bestätigte Gefahrenwarnungen</p>
</header>

<div class="container">
    <div class="grid">
        <div class="card">
            <h2>Serverstatus</h2>
            <div class="value green">ONLINE</div>
        </div>

        <div class="card">
            <h2>Verbundene Clients</h2>
            <div class="value blue" id="clientCount">0</div>
        </div>

        <div class="card">
            <h2>Aktive Fahrräder</h2>
            <div class="value orange" id="bikeCount">0</div>
        </div>

        <div class="card">
            <h2>Gefahrenbereiche</h2>
            <div class="value red" id="clusterCount">0</div>
        </div>

    </div>

    <div class="actions">
        <button onclick="sendSingleWarning()">Technische Einzelmeldung</button>
        <button class="blue" onclick="sendConfirmedWarning()">Bestätigungsregel prüfen</button>
        <button class="gray-button" onclick="clearWarnings()">Warnungen löschen</button>
        <button class="red-button" onclick="resetDatabase()">Datenbank komplett löschen</button>
    </div>

    <div class="hint">
        Eine Einzelmeldung wird gespeichert. Erst ab der eingestellten Anzahl verschiedener Fahrräder im Warnradius wird der Gefahrenbereich bestätigt und verteilt.
        Beim Serverstart können zusätzlich bestätigte Smart-City-Gefahren geladen werden.
    </div>

    <h2 class="section-title">Aktive Fahrräder</h2>
    <table>
        <thead>
            <tr>
                <th>Bike-ID</th>
                <th>Position</th>
                <th>Status</th>
                <th>Teilen</th>
                <th>Letztes Signal</th>
            </tr>
        </thead>
        <tbody id="bikeTable">
            <tr><td colspan="5">Noch keine Fahrräder verbunden.</td></tr>
        </tbody>
    </table>

    <h2 class="section-title">Gefahrenbereiche</h2>
    <table>
        <thead>
            <tr>
                <th>ID</th>
                <th>Typ</th>
                <th>Status</th>
                <th>Fahrräder</th>
                <th>Position</th>
                <th>Letzte Meldung</th>
                <th>Quellen</th>
            </tr>
        </thead>
        <tbody id="clusterTable">
            <tr><td colspan="7">Noch keine Gefahrenbereiche vorhanden.</td></tr>
        </tbody>
    </table>

    <h2 class="section-title">Letzte Einzelmeldungen</h2>
    <table>
        <thead>
            <tr>
                <th>Zeit</th>
                <th>Typ</th>
                <th>Meldung</th>
                <th>Quelle</th>
                <th>Status</th>
                <th>Gruppe</th>
                <th>Position</th>
            </tr>
        </thead>
        <tbody id="warningTable">
            <tr><td colspan="7">Noch keine Warnungen empfangen.</td></tr>
        </tbody>
    </table>

    <div class="footer">Dashboard aktualisiert sich automatisch jede Sekunde.</div>
</div>

<script>
function statusBadge(status) {
    if (status === "bestätigt") {
        return `<span class="badge-green">bestätigt</span>`;
    }
    return `<span class="badge-gray">unbestätigt</span>`;
}

async function loadState() {
    try {
        const response = await fetch("/api/state");
        const data = await response.json();

        document.getElementById("clientCount").innerText = data.client_count;
        document.getElementById("bikeCount").innerText = data.bike_count;
        document.getElementById("clusterCount").innerText = data.confirmed_cluster_count + " / " + data.cluster_count;

        const bikeTable = document.getElementById("bikeTable");
        bikeTable.innerHTML = "";

        if (data.bikes.length === 0) {
            bikeTable.innerHTML = '<tr><td colspan="5">Noch keine Fahrräder verbunden.</td></tr>';
        } else {
            data.bikes.forEach(bike => {
                bikeTable.innerHTML += `
                    <tr>
                        <td><span class="badge">${bike.bike_id}</span></td>
                        <td>${Number(bike.lat).toFixed(5)}, ${Number(bike.lon).toFixed(5)}</td>
                        <td>${bike.visible ? "sichtbar" : "nicht sichtbar"}</td>
                        <td>${bike.share_warnings === false ? "AUS" : "AN"}</td>
                        <td>${bike.last_seen}</td>
                    </tr>
                `;
            });
        }

        const clusterTable = document.getElementById("clusterTable");
        clusterTable.innerHTML = "";

        if (data.danger_clusters.length === 0) {
            clusterTable.innerHTML = '<tr><td colspan="7">Noch keine Gefahrenbereiche vorhanden.</td></tr>';
        } else {
            data.danger_clusters.forEach(cluster => {
                clusterTable.innerHTML += `
                    <tr>
                        <td>#${cluster.cluster_id}</td>
                        <td><span class="badge">${cluster.type_name}</span></td>
                        <td>${statusBadge(cluster.status)}</td>
                        <td>${cluster.count} Fahrräder<br><small>${cluster.detections} Meldungen</small></td>
                        <td>${Number(cluster.lat).toFixed(5)}, ${Number(cluster.lon).toFixed(5)}</td>
                        <td>${cluster.last_seen}</td>
                        <td>${cluster.sources || "-"}</td>
                    </tr>
                `;
            });
        }

        const warningTable = document.getElementById("warningTable");
        warningTable.innerHTML = "";

        if (data.warnings.length === 0) {
            warningTable.innerHTML = '<tr><td colspan="7">Noch keine Warnungen empfangen.</td></tr>';
        } else {
            data.warnings.forEach(warning => {
                warningTable.innerHTML += `
                    <tr>
                        <td>${warning.time}</td>
                        <td><span class="badge">${warning.type_name}</span></td>
                        <td>${warning.message}</td>
                        <td>${warning.source}</td>
                        <td>${statusBadge(warning.status)}</td>
                        <td>#${warning.cluster_id} (${warning.cluster_count})</td>
                        <td>${Number(warning.lat).toFixed(5)}, ${Number(warning.lon).toFixed(5)}</td>
                    </tr>
                `;
            });
        }
    } catch (error) {
        console.log("Fehler beim Laden:", error);
    }
}

async function clearWarnings() {
    await fetch("/api/clear", {method: "POST"});
    loadState();
}

async function resetDatabase() {
    const ok = confirm("Datenbank wirklich komplett löschen? Danach sind alle gespeicherten Gefahren weg.");
    if (!ok) {
        return;
    }

    const response = await fetch("/api/reset_database", {method: "POST"});
    const data = await response.json();

    if (data.ok) {
        alert("Datenbank wurde komplett gelöscht.");
    } else if (data.message) {
        alert(data.message);
    }

    loadState();
}

async function sendSingleWarning() {
    const response = await fetch("/api/test_warning", {method: "POST"});
    const data = await response.json();
    if (!data.ok && data.message) {
        alert(data.message);
    }
    loadState();
}

async function sendConfirmedWarning() {
    const response = await fetch("/api/test_confirmed_warning", {method: "POST"});
    const data = await response.json();
    if (!data.ok && data.message) {
        alert(data.message);
    }
    loadState();
}

setInterval(loadState, 1000);
loadState();
</script>
</body>
</html>
"""


@app.route("/")
def dashboard():
    return render_template_string(DASHBOARD_HTML)


@app.route("/api/state")
def api_state():
    ensure_smart_city_memory_loaded()

    with state_lock:
        bike_list = active_bike_list()
        clusters = dashboard_clusters()
        confirmed_count = len([cluster for cluster in danger_clusters if cluster.get("confirmed")])

        return jsonify({
            "server": "online",
            "client_count": len(clients),
            "bike_count": len(bike_list),
            "warning_count": len(warnings),
            "cluster_count": len(danger_clusters),
            "confirmed_cluster_count": confirmed_count,
            "warning_radius_m": WARNING_RADIUS_M,
            "confirmation_count": CONFIRMATION_COUNT,
            "bikes": bike_list,
            "danger_clusters": list(reversed(clusters[-50:])),
            "warnings": list(reversed(warnings[-50:]))
        })


@app.route("/api/clear", methods=["POST"])
def api_clear():
    global warning_counter, cluster_counter

    with state_lock:
        warnings.clear()
        danger_clusters.clear()
        delivered_alerts.clear()
        warning_counter = 0
        cluster_counter = 0

    print("[SERVER] Warnungen und Gefahrenbereiche gelöscht.")
    save_dangers_to_file()

    if ENABLE_SMART_CITY_MEMORY:
        load_demo_dortmund_warnings()
        print("[SERVER] Smart-City-Gedächtnis nach dem Löschen neu geladen.")

    return jsonify({"ok": True})


@app.route("/api/reset_database", methods=["POST"])
def api_reset_database():
    global warning_counter, cluster_counter

    with state_lock:
        warnings.clear()
        danger_clusters.clear()
        delivered_alerts.clear()
        warning_counter = 0
        cluster_counter = 0

        try:
            with open(DANGERS_FILE, "w", encoding="utf-8") as file:
                json.dump([], file, ensure_ascii=False, indent=2)

            print("[SERVER] Datenbank komplett gelöscht. dangers.json ist jetzt leer.")
            return jsonify({"ok": True, "message": "Datenbank komplett gelöscht."})

        except Exception as e:
            print(f"[SERVER] Datenbank konnte nicht gelöscht werden: {e}")
            return jsonify({"ok": False, "message": str(e)})


@app.route("/api/test_warning", methods=["POST"])
def api_test_warning():
    with state_lock:
        bike_list = active_bike_list()

        if not bike_list:
            return jsonify({
                "ok": False,
                "message": "Kein aktives Fahrrad vorhanden. Bitte App starten und Fahrt starten."
            })

        test_bike = bike_list[0]

        data = {
            "type": "pothole",
            "message": "Technische Einzelmeldung an aktueller Fahrradposition.",
            "lat": float(test_bike["lat"]),
            "lon": float(test_bike["lon"]),
            "bike_id": test_bike["bike_id"],
            "source": "server_dashboard"
        }

        warning, cluster = register_warning_detection(data)
        prepared = prepare_local_detection_alert(warning, test_bike["bike_id"])

        if cluster.get("confirmed"):
            prepared.extend(prepare_confirmed_cluster_alerts(cluster))

    print(
        f"[SERVER] Technische Einzelmeldung erstellt: "
        f"{warning['type_name']} Gruppe #{warning['cluster_id']} "
        f"Status: {warning['status']}"
    )

    emit_prepared_alerts(prepared)

    return jsonify({
        "ok": True,
        "warning": warning,
        "cluster_confirmed": cluster.get("confirmed", False)
    })


@app.route("/api/test_confirmed_warning", methods=["POST"])
def api_test_confirmed_warning():
    with state_lock:
        bike_list = active_bike_list()

        if not bike_list:
            return jsonify({
                "ok": False,
                "message": "Kein aktives Fahrrad vorhanden. Bitte App starten und Fahrt starten."
            })

        test_bike = bike_list[0]
        prepared = []
        last_warning = None
        last_cluster = None

        for index in range(CONFIRMATION_COUNT):
            virtual_bike_id = f"demo_bike_{index + 1}"

            data = {
                "type": "pothole",
                "message": "Bestätigungsregel geprüft: Schlagloch von verschiedenen Fahrrädern.",
                "lat": float(test_bike["lat"]),
                "lon": float(test_bike["lon"]),
                "bike_id": virtual_bike_id,
                "source": "server_dashboard"
            }

            last_warning, last_cluster = register_warning_detection(data)

        if last_warning is not None:
            prepared.extend(prepare_local_detection_alert(last_warning, test_bike["bike_id"]))

        if last_cluster is not None and last_cluster.get("confirmed"):
            prepared.extend(prepare_confirmed_cluster_alerts(last_cluster))

    print(
        f"[SERVER] Bestätigungsregel geprüft: "
        f"Gruppe #{last_cluster['cluster_id']} mit {last_cluster['count']} verschiedenen Fahrrädern."
    )

    emit_prepared_alerts(prepared)

    return jsonify({
        "ok": True,
        "cluster_id": last_cluster["cluster_id"],
        "count": last_cluster["count"],
        "confirmed": last_cluster["confirmed"]
    })


@socketio.on("connect")
def handle_connect(auth=None):
    sid = request.sid
    auth = auth if isinstance(auth, dict) else {}
    token = str(auth.get("token", ""))
    bike_id = str(auth.get("bike_id", ""))

    if token != VALID_APP_TOKEN:
        print(
            f"[SICHERHEIT] Verbindung abgelehnt: "
            f"ungültiges Token von {sid}"
        )
        return False

    with state_lock:
        clients[sid] = {
            "sid": sid,
            "bike_id": bike_id,
            "connected_at": current_time_text(),
            "authenticated": True
        }

    print(
        f"[SERVER] Autorisierter Client verbunden: "
        f"{sid} | Bike-ID: {bike_id or '-'}"
    )
    emit_bikes_update()


@socketio.on("disconnect")
def handle_disconnect():
    sid = request.sid

    removed_bikes = []

    with state_lock:
        if sid in clients:
            del clients[sid]

        for bike_id, bike in list(bikes.items()):
            if bike.get("sid") == sid:
                del bikes[bike_id]
                removed_bikes.append(bike_id)

    print(f"[SERVER] Client getrennt: {sid}")

    for bike_id in removed_bikes:
        print(f"[SERVER] Fahrrad entfernt: {bike_id}")

    emit_bikes_update()


@socketio.on("bike_position")
def handle_bike_position(data):
    bike_id = data.get("bike_id", f"bike_{request.sid[:5]}")
    visible = data.get("visible", True)
    share_warnings = bool(data.get("share_warnings", True))
    sid = request.sid
    prepared = []

    with state_lock:
        if sid in clients:
            clients[sid]["bike_id"] = bike_id

        if not visible:
            if bike_id in bikes:
                del bikes[bike_id]

            print(f"[SERVER] Fahrrad ausgeblendet: {bike_id}")

        else:
            lat = float(data.get("lat", 0))
            lon = float(data.get("lon", 0))

            bikes[bike_id] = {
                "bike_id": bike_id,
                "sid": sid,
                "lat": lat,
                "lon": lon,
                "visible": True,
                "share_warnings": share_warnings,
                "last_seen": current_time_text(),
                "last_seen_timestamp": time.time()
            }

            share_text = "AN" if share_warnings else "AUS"
            print(
                f"[SERVER] Position empfangen: "
                f"{bike_id} -> {lat:.5f}, {lon:.5f} | Teilen: {share_text}"
            )

            prepared = prepare_confirmed_alerts_for_bike(bikes[bike_id])

    emit_bikes_update()
    emit_prepared_alerts(prepared)


@socketio.on("gefahr_melden")
def handle_danger(data):
    prepared = []

    try:
        with state_lock:
            warning, cluster = register_warning_detection(data)
            bike_id = warning.get("bike_id")

            prepared.extend(
                prepare_local_detection_alert(
                    warning,
                    bike_id,
                    exclude_sid=None
                )
            )

            if cluster.get("confirmed"):
                prepared.extend(
                    prepare_confirmed_cluster_alerts(
                        cluster,
                        exclude_sid=None
                    )
                )

        print(
            f"[SERVER] Warnung empfangen: {warning['type_name']} "
            f"von {warning['source']} bei {warning['lat']:.5f}, {warning['lon']:.5f} | "
            f"Gruppe #{warning['cluster_id']} ({warning['cluster_count']}) | "
            f"Status: {warning['status']}"
        )

        emit_prepared_alerts(prepared)

    except Exception as e:
        print(f"[SERVER] Warnung konnte nicht verarbeitet werden: {e}")


if __name__ == "__main__":
    print("======================================")
    print(" BikeNET Server läuft")
    print(" Dashboard: http://127.0.0.1:5000")
    print(f" Warnradius: {WARNING_RADIUS_M} Meter")
    print(f" Bestätigung: {CONFIRMATION_COUNT} verschiedene Fahrräder im Bereich")
    print(" Smart-City-Gedächtnis:", "AN" if ENABLE_SMART_CITY_MEMORY else "AUS")
    print("======================================")

    ensure_smart_city_memory_loaded()

    socketio.run(
        app,
        host="0.0.0.0",
        port=5000,
        debug=False,
        allow_unsafe_werkzeug=True
    )
