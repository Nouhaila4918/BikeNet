import threading
import time
import math
import os
import json
import hashlib
import urllib.parse
import urllib.request
import socketio

from kivy.utils import platform

try:
    from plyer import gps
    GPS_AVAILABLE = True
except Exception:
    gps = None
    GPS_AVAILABLE = False

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.image import Image as KivyImage
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy_garden.mapview import MapView, MapMarker


SERVER_URL = "https://exponent-embassy-wanted.ngrok-free.dev"
APP_TOKEN = "bikenet-demo-token-2026"

# Direkte Verbindung ESP32-C3 -> Smartphone über USB-OTG.
USB_BAUDRATE = 115200
USB_PERMISSION_ACTION = "org.bikenet.bikenetwarnapp.USB_PERMISSION"

# GPS-Konfiguration
USE_PHONE_GPS = True
USE_GPS_DURING_RIDE = False

GERMANY_LAT = 51.1657
GERMANY_LON = 10.4515

FALLBACK_LAT = 51.5136
FALLBACK_LON = 7.4653

SIM_SPEED_KMH = 20.0
SIM_MOVE_INTERVAL_SECONDS = 0.5

ORANGE = (0.95, 0.48, 0.08, 1)
ORANGE_DARK = (0.85, 0.35, 0.02, 1)
GREEN_DARK = (0.0, 0.45, 0.1, 1)
BLUE = (0.10, 0.45, 0.85, 1)
RED = (0.90, 0.05, 0.04, 1)
RED_LIGHT = (1.0, 0.82, 0.76, 1)
WHITE = (1, 1, 1, 1)
LIGHT_BG = (0.96, 0.97, 0.96, 1)
DARK_TEXT = (0.12, 0.12, 0.12, 1)
GRAY = (0.35, 0.39, 0.43, 1)
LIGHT_GRAY = (0.94, 0.94, 0.94, 1)

BIKE_MARKER_ORIGINAL = "bike_orange_small.png"
BIKE_MARKER = "bike_orange_small.png"
BIKE_MARKER_GREEN = "bike_green_small.png"
BIKE_MARKER_BLUE = "bike_blue_small.png"
BIKE_MARKER_RED = "bike_red_small.png"
BIKE_MARKER_PURPLE = "bike_purple_small.png"
FOREIGN_BIKE_MARKERS = (
    BIKE_MARKER_GREEN,
    BIKE_MARKER_BLUE,
    BIKE_MARKER_RED,
    BIKE_MARKER_PURPLE,
)
DANGER_MARKER = "danger_marker.png"
TARGET_MARKER = "target_marker.png"

DESTINATIONS = {
    "dortmund": (51.5136, 7.4653),
    "dortmund mitte": (51.5136, 7.4653),
    "innenstadt dortmund": (51.5136, 7.4653),
    "alter markt": (51.5133, 7.4666),
    "dortmund alter markt": (51.5133, 7.4666),
    "reinoldikirche": (51.5144, 7.4667),
    "dortmund reinoldikirche": (51.5144, 7.4667),
    "kampstraße": (51.5140, 7.4621),
    "kampstrasse": (51.5140, 7.4621),
    "dortmund kampstraße": (51.5140, 7.4621),
    "dortmund kampstrasse": (51.5140, 7.4621),
    "stadtgarten dortmund": (51.5102, 7.4636),
    "stadtgarten": (51.5102, 7.4636),
    "dortmund hauptbahnhof": (51.5179, 7.4593),
    "dortmund hbf": (51.5179, 7.4593),
    "hbf dortmund": (51.5179, 7.4593),
    "hauptbahnhof dortmund": (51.5179, 7.4593),
    "dortmunder u": (51.5139, 7.4526),
    "dortmund u": (51.5139, 7.4526),
    "u dortmund": (51.5139, 7.4526),
    "kreuzviertel": (51.5008, 7.4515),
    "dortmund kreuzviertel": (51.5008, 7.4515),
    "unionviertel": (51.5126, 7.4455),
    "dortmund unionviertel": (51.5126, 7.4455),
    "nordstadt": (51.5281, 7.4630),
    "dortmund nordstadt": (51.5281, 7.4630),
    "hafen": (51.5305, 7.4438),
    "dortmund hafen": (51.5305, 7.4438),
    "borsigplatz": (51.5261, 7.4826),
    "dortmund borsigplatz": (51.5261, 7.4826),
    "westfalenpark": (51.4965, 7.4769),
    "dortmund westfalenpark": (51.4965, 7.4769),
    "rombergpark": (51.4780, 7.4648),
    "dortmund rombergpark": (51.4780, 7.4648),
    "zoo dortmund": (51.4773, 7.4657),
    "dortmund zoo": (51.4773, 7.4657),
    "signal iduna park": (51.4926, 7.4519),
    "stadion dortmund": (51.4926, 7.4519),
    "westfalenstadion": (51.4926, 7.4519),
    "westfalenhallen": (51.4968, 7.4553),
    "dortmund westfalenhallen": (51.4968, 7.4553),
    "phoenix see": (51.4908, 7.5125),
    "dortmund phoenix see": (51.4908, 7.5125),
    "hörde": (51.4893, 7.5002),
    "hoerde": (51.4893, 7.5002),
    "dortmund hörde": (51.4893, 7.5002),
    "dortmund hoerde": (51.4893, 7.5002),
    "phoenix west": (51.4880, 7.4853),
    "dortmund phoenix west": (51.4880, 7.4853),
    "aplerbeck": (51.4898, 7.5545),
    "dortmund aplerbeck": (51.4898, 7.5545),
    "brackel": (51.5186, 7.5484),
    "dortmund brackel": (51.5186, 7.5484),
    "asseln": (51.5285, 7.5912),
    "dortmund asseln": (51.5285, 7.5912),
    "wickede": (51.5352, 7.6233),
    "dortmund wickede": (51.5352, 7.6233),
    "scharnhorst": (51.5501, 7.5228),
    "dortmund scharnhorst": (51.5501, 7.5228),
    "eving": (51.5545, 7.4624),
    "dortmund eving": (51.5545, 7.4624),
    "mengede": (51.5705, 7.3746),
    "dortmund mengede": (51.5705, 7.3746),
    "hombruch": (51.4778, 7.4381),
    "dortmund hombruch": (51.4778, 7.4381),
    "lütgendortmund": (51.5002, 7.3385),
    "luetgendortmund": (51.5002, 7.3385),
    "dortmund lütgendortmund": (51.5002, 7.3385),
    "dortmund luetgendortmund": (51.5002, 7.3385),
    "barop": (51.4799, 7.4184),
    "dortmund barop": (51.4799, 7.4184),
    "tu dortmund": (51.4927, 7.4146),
    "uni dortmund": (51.4927, 7.4146),
    "dortmund universität": (51.4927, 7.4146),
    "dortmund universitaet": (51.4927, 7.4146),
    "technische universität dortmund": (51.4927, 7.4146),
    "technische universitaet dortmund": (51.4927, 7.4146),
    "fh dortmund": (51.4911, 7.4112),
    "fachhochschule dortmund": (51.4911, 7.4112),
    "fh dortmund sonnenstraße": (51.5065, 7.4523),
    "fh dortmund sonnenstrasse": (51.5065, 7.4523),
    "sonnenstraße": (51.5065, 7.4523),
    "sonnenstrasse": (51.5065, 7.4523),
    "klinikum dortmund": (51.5051, 7.4581),
    "dortmund klinikum": (51.5051, 7.4581),
    "ostwall": (51.5116, 7.4720),
    "dortmund ostwall": (51.5116, 7.4720),
    "dorstfeld": (51.5110, 7.4239),
    "dortmund dorstfeld": (51.5110, 7.4239),
    "bochum": (51.4818, 7.2162),
    "essen": (51.4556, 7.0116),
    "duisburg": (51.4344, 6.7623),
    "wuppertal": (51.2562, 7.1508),
    "köln": (50.9375, 6.9603),
    "koeln": (50.9375, 6.9603),
    "bonn": (50.7374, 7.0982),
    "düsseldorf": (51.2277, 6.7735),
    "duesseldorf": (51.2277, 6.7735),
    "münster": (51.9607, 7.6261),
    "muenster": (51.9607, 7.6261),
    "aachen": (50.7753, 6.0839),
    "bielefeld": (52.0302, 8.5325),
    "berlin": (52.5200, 13.4050),
    "hamburg": (53.5511, 9.9937),
    "münchen": (48.1351, 11.5820),
    "muenchen": (48.1351, 11.5820),
    "frankfurt": (50.1109, 8.6821),
    "stuttgart": (48.7758, 9.1829)
}


if platform != "android":
    Window.size = (390, 840)
Window.clearcolor = LIGHT_BG


def create_marker_icons():
    try:
        from PIL import Image, ImageDraw

        def draw_bike_icon(path):
            img = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            draw.ellipse((6, 6, 90, 90), fill=(245, 125, 20, 255), outline=(255, 255, 255, 255), width=4)

            draw.ellipse((22, 56, 42, 76), outline=(255, 255, 255, 255), width=5)
            draw.ellipse((58, 56, 78, 76), outline=(255, 255, 255, 255), width=5)
            draw.line((32, 66, 47, 48, 62, 66, 42, 66, 52, 56), fill=(255, 255, 255, 255), width=5, joint="curve")
            draw.line((47, 48, 55, 42), fill=(255, 255, 255, 255), width=5)
            draw.line((55, 42, 65, 42), fill=(255, 255, 255, 255), width=5)
            draw.line((47, 48, 42, 38), fill=(255, 255, 255, 255), width=5)
            draw.line((40, 38, 50, 38), fill=(255, 255, 255, 255), width=5)
            draw.ellipse((43, 26, 55, 38), fill=(255, 255, 255, 255))
            img.save(path)

        if not os.path.exists(BIKE_MARKER):
            if os.path.exists(BIKE_MARKER_ORIGINAL):
                try:
                    img = Image.open(BIKE_MARKER_ORIGINAL).convert("RGBA")
                    img.thumbnail((96, 96), Image.LANCZOS)
                    canvas = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
                    x = (120 - img.width) // 2
                    y = (120 - img.height) // 2
                    canvas.paste(img, (x, y), img)
                    canvas.save(BIKE_MARKER)
                except Exception:
                    draw_bike_icon(BIKE_MARKER)
            else:
                draw_bike_icon(BIKE_MARKER)

        def make_pin(path, color):
            img = Image.new("RGBA", (34, 44), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.ellipse((7, 3, 27, 23), fill=color)
            draw.polygon([(17, 42), (8, 22), (26, 22)], fill=color)
            draw.ellipse((13, 9, 21, 17), fill=(255, 255, 255, 255))
            img.save(path)

        make_pin(DANGER_MARKER, (230, 60, 35, 255))
        make_pin(TARGET_MARKER, (245, 145, 20, 255))

    except Exception as e:
        print(f"[MARKER] Fehler: {e}")

def create_marker(lat, lon, source_path=None):
    if source_path and os.path.exists(source_path):
        marker = MapMarker(lat=lat, lon=lon, source=source_path)
    else:
        marker = MapMarker(lat=lat, lon=lon)

    if source_path and "bike" in str(source_path).lower():
        marker.size_hint = (None, None)
        marker.size = (dp(44), dp(44))
        try:
            marker.anchor_x = 0.5
            marker.anchor_y = 0.5
        except Exception:
            pass

    return marker


def bike_marker_for_id(bike_id):
    """Ordnet jedem fremden Fahrrad einen stabilen Farbmarker zu."""
    digest = hashlib.sha256(str(bike_id).encode("utf-8")).digest()
    return FOREIGN_BIKE_MARKERS[digest[0] % len(FOREIGN_BIKE_MARKERS)]


def get_bikenet_data_dir():
    """Liefert das private Datenverzeichnis von App und Android-Service."""
    if platform == "android":
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mActivity
        context = activity.getApplicationContext()
        return str(context.getFilesDir().getAbsolutePath())

    return os.getcwd()


def atomic_write_json(path, data):
    """Schreibt JSON atomar, damit keine unvollständige Datei gelesen wird."""
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False)
    os.replace(tmp_path, path)


def bikenet_write_service_state(app_obj=None, ride_active=None):
    """Speichert den aktuellen Fahrt- und Positionszustand für den USB-Service."""
    try:
        active = bool(
            ride_active
            if ride_active is not None
            else getattr(app_obj, "ride_running", False)
        )
        data = {
            "ride_active": active,
            "bike_id": str(getattr(app_obj, "bike_id", "bike_app_01")),
            "lat": float(getattr(app_obj, "current_lat", FALLBACK_LAT)),
            "lon": float(getattr(app_obj, "current_lon", FALLBACK_LON)),
            "share_warnings": bool(
                getattr(app_obj, "share_warnings_enabled", True)
            ),
            "timestamp": time.time(),
        }
        path = os.path.join(get_bikenet_data_dir(), "ride_state.json")
        atomic_write_json(path, data)
        print("[BIKENET] Service-State geschrieben:", data)
    except Exception as exc:
        print("[BIKENET] Service-State Fehler:", exc)

class RoundedCard(BoxLayout):
    def __init__(self, bg_color=WHITE, radius=18, **kwargs):
        super().__init__(**kwargs)

        with self.canvas.before:
            self.bg_color = Color(*bg_color)
            self.rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(radius)]
            )

        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size

    def set_bg(self, color):
        self.bg_color.rgba = color


class StatusCard(RoundedCard):
    def __init__(self, **kwargs):
        super().__init__(
            bg_color=(0.82, 0.95, 0.84, 1),
            orientation="vertical",
            padding=dp(12),
            spacing=dp(4),
            **kwargs
        )

        self.size_hint_y = None
        self.height = dp(76)

        self.title_label = Label(
            text="Status: Bereit",
            font_size="17sp",
            bold=True,
            color=DARK_TEXT,
            halign="left",
            valign="middle"
        )
        self.title_label.bind(size=self.title_label.setter("text_size"))

        self.text_label = Label(
            text="Route wählen und Fahrt starten.",
            font_size="13sp",
            color=DARK_TEXT,
            halign="left",
            valign="top"
        )
        self.text_label.bind(size=self.text_label.setter("text_size"))

        self.add_widget(self.title_label)
        self.add_widget(self.text_label)

    def set_safe(self, text="Route wählen und Fahrt starten."):
        self.set_bg((0.82, 0.95, 0.84, 1))
        self.title_label.text = "Status: Bereit"
        self.text_label.text = text

    def set_warning(self, title, source):
        self.set_bg(RED_LIGHT)
        self.title_label.text = "Achtung"
        self.text_label.text = f"{title} in der Nähe."

    def set_running(self):
        self.set_bg((1.0, 0.93, 0.82, 1))
        self.title_label.text = "Status: Aktiv"
        self.text_label.text = "Fahrt läuft. Gefahrenwarnungen sind aktiv."

    def set_arrived(self):
        self.set_bg((0.82, 0.95, 0.84, 1))
        self.title_label.text = "Ziel erreicht"
        self.text_label.text = "Die Fahrt ist am Ziel angekommen."


class MiniStatCard(RoundedCard):
    def __init__(self, title, value, color, **kwargs):
        super().__init__(
            bg_color=WHITE,
            orientation="vertical",
            padding=dp(7),
            spacing=dp(1),
            **kwargs
        )

        self.size_hint_y = None
        self.height = dp(54)

        title_label = Label(
            text=title,
            font_size="10sp",
            color=(0.35, 0.35, 0.35, 1),
            halign="center",
            valign="middle",
            size_hint_y=None,
            height=dp(18)
        )
        title_label.bind(size=title_label.setter("text_size"))

        self.value_label = Label(
            text=value,
            font_size="15sp",
            bold=True,
            color=color,
            halign="center",
            valign="middle"
        )
        self.value_label.bind(size=self.value_label.setter("text_size"))

        self.add_widget(title_label)
        self.add_widget(self.value_label)

    def set_value(self, value):
        self.value_label.text = value


class OrangeButton(Button):
    def __init__(self, text, bg_color=ORANGE, **kwargs):
        super().__init__(**kwargs)
        self.text = text
        self.font_size = "12sp"
        self.bold = True
        self.color = WHITE
        self.background_normal = ""
        self.background_color = bg_color
        self.size_hint_y = None
        self.height = dp(44)


# Android-Benachrichtigungen
def request_bikenet_notification_permission():
    if platform != "android":
        return

    try:
        from jnius import autoclass
        Build = autoclass("android.os.Build")

        if Build.VERSION.SDK_INT >= 33:
            try:
                from android.permissions import request_permissions
                request_permissions(["android.permission.POST_NOTIFICATIONS"])
                print("[ANDROID] POST_NOTIFICATIONS angefragt.")
            except Exception as e:
                print("[ANDROID] Notification Permission Fehler:", e)

    except Exception as e:
        print("[ANDROID] Permission Check Fehler:", e)


def send_bikenet_android_notification(title, message):
    if platform != "android":
        return False

    try:
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mActivity
        context = activity.getApplicationContext()

        Build = autoclass("android.os.Build")
        PendingIntent = autoclass("android.app.PendingIntent")
        Notification = autoclass("android.app.Notification")
        NotificationManager = autoclass("android.app.NotificationManager")
        Context = autoclass("android.content.Context")
        Builder = autoclass("android.app.Notification$Builder")

        channel_id = "bikenet_warning_channel_v6"
        manager = context.getSystemService(Context.NOTIFICATION_SERVICE)

        if Build.VERSION.SDK_INT >= 26:
            NotificationChannel = autoclass("android.app.NotificationChannel")
            channel = NotificationChannel(
                channel_id,
                "BikeNET Warnungen",
                NotificationManager.IMPORTANCE_HIGH
            )
            channel.setDescription("Gefahrenwarnungen im Vordergrund")
            channel.enableVibration(True)
            channel.enableLights(True)
            manager.createNotificationChannel(channel)
            builder = Builder(context, channel_id)
        else:
            builder = Builder(context)

        pm = context.getPackageManager()
        intent = pm.getLaunchIntentForPackage(context.getPackageName())

        flags = PendingIntent.FLAG_UPDATE_CURRENT
        if Build.VERSION.SDK_INT >= 23:
            flags = flags | PendingIntent.FLAG_IMMUTABLE

        pending_intent = PendingIntent.getActivity(context, 9001, intent, flags)

        icon = context.getApplicationInfo().icon
        if icon == 0 or not icon:
            icon = 17301543

        builder.setSmallIcon(icon)
        builder.setContentTitle(str(title))
        builder.setContentText(str(message))
        builder.setContentIntent(pending_intent)
        builder.setAutoCancel(True)
        builder.setOngoing(False)
        builder.setDefaults(Notification.DEFAULT_ALL)
        builder.setCategory(Notification.CATEGORY_ALARM)

        if Build.VERSION.SDK_INT >= 21:
            builder.setPriority(Notification.PRIORITY_MAX)
            builder.setVisibility(Notification.VISIBILITY_PUBLIC)

        if Build.VERSION.SDK_INT >= 26:
            builder.setTimeoutAfter(6000)

        builder.setFullScreenIntent(pending_intent, True)

        notification_id = 9002
        manager.notify(notification_id, builder.build())
        print("[ANDROID] Notification erfolgreich an System übergeben.")
        return True

    except Exception as e:
        print("[ANDROID] Notification Fehler:", e)
        return False


class BikeNetApp(App):

    def load_or_create_bike_id(self):
        import os
        import json
        import uuid

        try:
            file_path = os.path.join(self.user_data_dir, "bike_id.json")

            if os.path.exists(file_path):
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                bike_id = data.get("bike_id")
                if bike_id:
                    print(f"[APP] Bestehende Bike-ID geladen: {bike_id}")
                    return bike_id

            new_bike_id = "bike_" + uuid.uuid4().hex[:8]

            with open(file_path, "w", encoding="utf-8") as f:
                json.dump({"bike_id": new_bike_id}, f)

            print(f"[APP] Neue Bike-ID erstellt: {new_bike_id}")
            return new_bike_id

        except Exception as e:
            print(f"[APP] Bike-ID konnte nicht gespeichert werden: {e}")
            return "bike_" + uuid.uuid4().hex[:8]


    def build(self):
        create_marker_icons()

        self.title = "BikeNET WarnApp"
        Clock.schedule_once(lambda dt: request_bikenet_notification_permission(), 1)

        self.sio = socketio.Client()
        self.sio.on("connect", self.on_server_connected)
        self.sio.on("disconnect", self.on_server_disconnected)
        self.sio.on("neue_warnung_empfangen", self.handle_server_warning)
        self.sio.on("bikes_update", self.handle_bikes_update)

        self.server_connected = False
        self.ride_running = False
        self.bike_id = self.load_or_create_bike_id()
        print(f"[APP] Bike-ID: {self.bike_id}")

        self.move_event = None

        self.current_lat = FALLBACK_LAT
        self.current_lon = FALLBACK_LON
        self.target_lat = None
        self.target_lon = None
        self.target_name = ""

        self.target_marker = None
        self.my_bike_marker = None

        self.route_points = []
        self.route_index = 0
        self.route_total_distance_km = 0

        self.last_danger_id = None
        self.danger_markers = []
        self.bike_markers = {}

        self.warning_cooldown_seconds = 3
        self.last_warning_times = {}
        self.last_any_warning_time = 0
        self.popup_is_open = False
        self.warning_count = 0
        self.share_warnings_enabled = True
        self.service_started = False
        self.usb_permission_event = None
        self.usb_permission_deadline = 0
        self.usb_requested_device_id = None
        self.last_usb_event_id = None
        self.last_usb_status_timestamp = 0

        self.gps_active = False
        self.gps_ready = False
        self.gps_last_fix_time = 0
        self.gps_accuracy = None
        self.android_location_manager = None
        self.android_location_event = None
        self.gps_wait_started_at = 0

        threading.Thread(target=self.connect_to_server, daemon=True).start()

        app_root = AnchorLayout(
            anchor_x="center",
            anchor_y="center"
        )

        root = BoxLayout(
            orientation="vertical",
            padding=[dp(10), dp(6), dp(10), dp(6)],
            spacing=dp(6),
            size_hint=(None, 1),
            width=dp(390)
        )

        header_card = RoundedCard(
            bg_color=WHITE,
            orientation="vertical",
            padding=dp(8),
            spacing=dp(0)
        )
        header_card.size_hint_y = None
        header_card.height = dp(108)

        logo = KivyImage(
            source="logo_app.png",
            size_hint_y=None,
            height=dp(84),
            allow_stretch=True,
            keep_ratio=True
        )

        title = Label(
            text="",
            font_size="15sp",
            bold=True,
            color=DARK_TEXT,
            size_hint_y=None,
            height=dp(22)
        )

        header_card.add_widget(logo)
        header_card.add_widget(title)
        root.add_widget(header_card)

        status_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(34)
        )

        self.server_label = Label(
            text="Server: prüfe",
            font_size="11sp",
            color=ORANGE_DARK,
            bold=True,
            halign="center",
            valign="middle"
        )
        self.server_label.bind(size=self.server_label.setter("text_size"))

        self.share_button = Button(
            text="Teilen: AN",
            font_size="10sp",
            bold=True,
            color=WHITE,
            background_normal="",
            background_color=GREEN_DARK,
            size_hint_x=None,
            width=dp(112),
            size_hint_y=None,
            height=dp(30)
        )
        self.share_button.bind(on_press=self.toggle_warning_sharing)

        self.sensor_label = Label(
            text="USB: nicht verbunden",
            font_size="10sp",
            color=RED,
            bold=True,
            halign="center",
            valign="middle",
            size_hint_x=None,
            width=dp(118)
        )
        self.sensor_label.bind(size=self.sensor_label.setter("text_size"))

        status_row.add_widget(self.server_label)
        status_row.add_widget(self.sensor_label)
        status_row.add_widget(self.share_button)
        root.add_widget(status_row)

        self.update_usb_status(False, "USB: bereit")

        route_card = RoundedCard(
            bg_color=WHITE,
            orientation="vertical",
            padding=dp(8),
            spacing=dp(5)
        )
        route_card.size_hint_y = None
        route_card.height = dp(102)

        route_title = Label(
            text="MEINE FAHRT",
            font_size="11sp",
            bold=True,
            color=GREEN_DARK,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(16)
        )
        route_title.bind(size=route_title.setter("text_size"))
        route_card.add_widget(route_title)

        start_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(34)
        )

        start_label = Label(
            text="Start",
            font_size="12sp",
            bold=True,
            color=DARK_TEXT,
            size_hint_x=None,
            width=dp(48)
        )

        self.start_input = TextInput(
            text="Mein Standort",
            hint_text="Start, z.B. Dortmund Hbf",
            multiline=False,
            readonly=False,
            font_size="12sp",
            foreground_color=DARK_TEXT,
            background_color=LIGHT_GRAY,
            padding=[dp(8), dp(7), dp(8), dp(6)]
        )

        start_row.add_widget(start_label)
        start_row.add_widget(self.start_input)

        end_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(34)
        )

        end_label = Label(
            text="Ende",
            font_size="12sp",
            bold=True,
            color=DARK_TEXT,
            size_hint_x=None,
            width=dp(48)
        )

        self.destination_input = TextInput(
            hint_text="z.B. Kampstraße, Phoenix See, TU Dortmund",
            text="",
            multiline=False,
            font_size="12sp",
            foreground_color=DARK_TEXT,
            background_color=LIGHT_GRAY,
            padding=[dp(8), dp(7), dp(8), dp(6)]
        )

        route_button = Button(
            text="PLANEN",
            font_size="11sp",
            bold=True,
            color=WHITE,
            background_normal="",
            background_color=ORANGE,
            size_hint_x=None,
            width=dp(78)
        )
        route_button.bind(on_press=self.set_destination)

        end_row.add_widget(end_label)
        end_row.add_widget(self.destination_input)
        end_row.add_widget(route_button)

        route_card.add_widget(start_row)
        route_card.add_widget(end_row)
        root.add_widget(route_card)

        self.mapview = MapView(
            zoom=6,
            lat=GERMANY_LAT,
            lon=GERMANY_LON
        )
        root.add_widget(self.mapview)

        self.my_bike_marker = create_marker(
            self.current_lat,
            self.current_lon,
            BIKE_MARKER
        )
        self.mapview.add_marker(self.my_bike_marker)

        stats_grid = GridLayout(
            cols=4,
            spacing=dp(5),
            size_hint_y=None,
            height=dp(58)
        )

        self.distance_card = MiniStatCard("DISTANZ", "-- km", BLUE)
        self.direction_card = MiniStatCard("RICHTUNG", "--", ORANGE_DARK)
        self.duration_card = MiniStatCard("FAHRZEIT", "-- min", GREEN_DARK)
        self.warning_card = MiniStatCard("WARNUNGEN", "0", RED)

        stats_grid.add_widget(self.distance_card)
        stats_grid.add_widget(self.direction_card)
        stats_grid.add_widget(self.duration_card)
        stats_grid.add_widget(self.warning_card)

        root.add_widget(stats_grid)

        self.info_card = RoundedCard(
            bg_color=WHITE,
            orientation="vertical",
            padding=dp(8),
            spacing=dp(2)
        )
        self.info_card.size_hint_y = None
        self.info_card.height = dp(54)

        self.info_label = Label(
            text="Bereit für die Fahrt\nGib ein Ziel ein und plane die Route.",
            font_size="11sp",
            color=DARK_TEXT,
            halign="left",
            valign="middle"
        )
        self.info_label.bind(size=self.info_label.setter("text_size"))
        self.info_card.add_widget(self.info_label)
        root.add_widget(self.info_card)

        self.status_card = StatusCard()
        root.add_widget(self.status_card)

        button_grid = GridLayout(
            cols=2,
            spacing=dp(6),
            size_hint_y=None,
            height=dp(100)
        )

        start_button = OrangeButton("STARTEN", ORANGE)
        start_button.bind(on_press=self.start_ride)

        stop_button = OrangeButton("STOPPEN", RED)
        stop_button.bind(on_press=self.stop_ride)

        location_button = OrangeButton("STANDORT", BLUE)
        location_button.bind(on_press=self.center_on_my_location)

        reset_button = OrangeButton("ZURÜCKSETZEN", GRAY)
        reset_button.bind(on_press=self.clear_map)

        button_grid.add_widget(start_button)
        button_grid.add_widget(stop_button)
        button_grid.add_widget(location_button)
        button_grid.add_widget(reset_button)

        root.add_widget(button_grid)

        Clock.schedule_interval(self.send_my_position_to_server, 2)
        Clock.schedule_interval(self.poll_usb_service_files, 0.5)
        Clock.schedule_once(lambda dt: self.start_phone_gps(), 1.0)

        app_root.add_widget(root)
        Clock.schedule_once(lambda dt: bikenet_write_service_state(self, False), 1)
        Clock.schedule_once(lambda dt: self.poll_usb_service_files(0), 1.2)
        return app_root

    def send_my_position_to_server(self, dt=None):
        if not self.ride_running:
            return

        bikenet_write_service_state(self, True)

        if not self.sio.connected:
            return

        data = {
            "bike_id": self.bike_id,
            "lat": self.current_lat,
            "lon": self.current_lon,
            "visible": True,
            "share_warnings": self.share_warnings_enabled,
        }
        try:
            self.sio.emit("bike_position", data)
            print(
                f"[APP] Eigene Position gesendet: "
                f"{self.current_lat:.5f}, {self.current_lon:.5f}"
            )
        except Exception as exc:
            print("[APP] Position konnte nicht gesendet werden:", exc)

    def hide_my_bike_on_server(self):
        if not self.sio.connected:
            return

        data = {
            "bike_id": self.bike_id,
            "lat": self.current_lat,
            "lon": self.current_lon,
            "visible": False,
            "share_warnings": self.share_warnings_enabled
        }

        self.sio.emit("bike_position", data)
        print("[APP] Eigenes Fahrrad vom Server ausgeblendet.")

    def connect_to_server(self):
        try:
            self.sio.connect(
                SERVER_URL,
                auth={
                    "token": APP_TOKEN,
                    "bike_id": self.bike_id,
                },
                headers={"ngrok-skip-browser-warning": "true"},
                transports=["polling"],
                wait_timeout=20
            )
            print("[APP] Mit Server verbunden.")
        except Exception as e:
            print(f"[APP] Server-Verbindung fehlgeschlagen: {e}")
            Clock.schedule_once(lambda dt: self.update_server_status(False))

    def on_server_connected(self):

        self.server_connected = True
        Clock.schedule_once(lambda dt: self.update_server_status(True))

    def on_server_disconnected(self):
        self.server_connected = False
        Clock.schedule_once(lambda dt: self.update_server_status(False))

    def update_server_status(self, connected):
        if connected:
            self.server_label.text = "Server: verbunden"
            self.server_label.color = GREEN_DARK
        else:
            self.server_label.text = "Server: offline"
            self.server_label.color = RED

    def update_usb_status(self, connected, text):
        if hasattr(self, "sensor_label"):
            self.sensor_label.text = str(text)
            self.sensor_label.color = GREEN_DARK if connected else RED

    def toggle_warning_sharing(self, instance):
        self.share_warnings_enabled = not self.share_warnings_enabled
        self.update_share_button()
        bikenet_write_service_state(self, self.ride_running)
        self.send_my_position_to_server()

    def update_share_button(self):
        if self.share_warnings_enabled:
            self.share_button.text = "Teilen: AN"
            self.share_button.background_color = GREEN_DARK
        else:
            self.share_button.text = "Teilen: AUS"
            self.share_button.background_color = GRAY

    def start_phone_gps(self):
        if not USE_PHONE_GPS:
            return

        self.gps_wait_started_at = time.time()

        if platform == "android":
            try:
                from android.permissions import request_permissions, Permission

                request_permissions([
                    Permission.ACCESS_FINE_LOCATION,
                    Permission.ACCESS_COARSE_LOCATION
                ])

                Clock.schedule_once(lambda dt: self.configure_and_start_gps(), 1.5)
                Clock.schedule_once(lambda dt: self.start_native_android_location(), 2.0)
                return

            except Exception as e:
                print(f"[GPS] Android-Berechtigung konnte nicht angefragt werden: {e}")

        self.configure_and_start_gps()

    def configure_and_start_gps(self):
        if not GPS_AVAILABLE:
            print("[GPS] Plyer GPS ist nicht verfügbar. Nutze Android LocationManager, falls möglich.")
            return

        try:
            gps.configure(
                on_location=self.on_gps_location,
                on_status=self.on_gps_status
            )
            gps.start(minTime=1000, minDistance=1)
            self.gps_active = True
            print("[GPS] Plyer GPS gestartet. Warte auf Standort...")

        except NotImplementedError:
            print("[GPS] GPS wird auf dieser Plattform nicht unterstützt.")

        except Exception as e:
            print(f"[GPS] GPS konnte nicht gestartet werden: {e}")

    def start_native_android_location(self):
        if platform != "android":
            return

        try:
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            LocationManager = autoclass("android.location.LocationManager")

            activity = PythonActivity.mActivity
            self.android_location_manager = activity.getSystemService(Context.LOCATION_SERVICE)
            self.android_location_providers = [
                LocationManager.GPS_PROVIDER,
                LocationManager.NETWORK_PROVIDER,
                LocationManager.PASSIVE_PROVIDER
            ]

            print("[GPS] Android LocationManager gestartet.")
            self.poll_native_android_location(0)

            if self.android_location_event is None:
                self.android_location_event = Clock.schedule_interval(
                    self.poll_native_android_location,
                    2.0
                )

        except Exception as e:
            print(f"[GPS] Android LocationManager konnte nicht gestartet werden: {e}")

    def poll_native_android_location(self, dt):
        if platform != "android" or self.android_location_manager is None:
            return

        best_location = None
        best_accuracy = None
        best_time = 0

        for provider in getattr(self, "android_location_providers", []):
            try:
                if not self.android_location_manager.isProviderEnabled(provider):
                    continue

                location = self.android_location_manager.getLastKnownLocation(provider)
                if location is None:
                    continue

                location_time = int(location.getTime())
                accuracy = float(location.getAccuracy()) if location.hasAccuracy() else 9999.0

                if (
                    best_location is None
                    or accuracy < best_accuracy
                    or location_time > best_time
                ):
                    best_location = location
                    best_accuracy = accuracy
                    best_time = location_time

            except Exception as e:
                print(f"[GPS] Provider {provider} konnte nicht gelesen werden: {e}")

        if best_location is not None:
            lat = float(best_location.getLatitude())
            lon = float(best_location.getLongitude())
            accuracy = best_accuracy
            self.apply_gps_position(lat, lon, accuracy)
            print(f"[GPS] Native Standort: {lat:.6f}, {lon:.6f}, Genauigkeit {accuracy:.0f} m")
        else:
            seconds = int(time.time() - self.gps_wait_started_at) if self.gps_wait_started_at else 0
            self.info_label.text = (
                "GPS wird gesucht.\n"
                f"Noch kein echter Standort empfangen ({seconds}s)."
            )

    def on_gps_status(self, stype, status):
        print(f"[GPS] Status: {stype} - {status}")

    def on_gps_location(self, **kwargs):
        try:
            lat = kwargs.get("lat", kwargs.get("latitude"))
            lon = kwargs.get("lon", kwargs.get("longitude"))
            accuracy = kwargs.get("accuracy", None)

            if lat is None or lon is None:
                return

            lat = float(lat)
            lon = float(lon)

            if accuracy is not None:
                try:
                    accuracy = float(accuracy)
                except Exception:
                    accuracy = None

            Clock.schedule_once(
                lambda dt: self.apply_gps_position(lat, lon, accuracy)
            )

        except Exception as e:
            print(f"[GPS] Fehler beim Lesen der GPS-Position: {e}")

    def apply_gps_position(self, lat, lon, accuracy=None):
        self.gps_ready = True
        self.gps_last_fix_time = time.time()
        self.gps_accuracy = accuracy

        if self.ride_running and not USE_GPS_DURING_RIDE:
            return

        self.current_lat = lat
        self.current_lon = lon

        if self.my_bike_marker:
            self.my_bike_marker.lat = lat
            self.my_bike_marker.lon = lon

        if self.target_lat is None:
            self.mapview.center_on(lat, lon)
            self.mapview.zoom = 16

            acc_text = ""
            if accuracy is not None:
                acc_text = f" | Genauigkeit: ca. {accuracy:.0f} m"

            self.info_label.text = (
                "GPS-Standort gefunden.\n"
                f"{lat:.5f}, {lon:.5f}{acc_text}"
            )

        if self.ride_running and USE_GPS_DURING_RIDE:
            self.update_route_display()
            self.send_my_position_to_server()

    def on_stop(self):
        try:
            if GPS_AVAILABLE and self.gps_active:
                gps.stop()
                print("[GPS] GPS gestoppt.")
        except Exception:
            pass

    def get_start_position(self):
        text = self.start_input.text.strip()

        if text == "" or text.lower() in ["mein standort", "mein standort / gps", "gps"]:
            if USE_PHONE_GPS and platform == "android" and not self.gps_ready:
                self.start_phone_gps()
                self.show_popup(
                    "GPS noch nicht bereit",
                    "Bitte kurz warten, bis die echte Handyposition gefunden wurde. Die App nutzt keine Dortmund-Mitte-Fallbackposition mehr."
                )
                self.info_label.text = (
                    "GPS wird gesucht.\n"
                    "Sobald Koordinaten erscheinen, nochmal PLANEN drücken."
                )
                return None, None

            return self.current_lat, self.current_lon

        lat, lon = self.find_destination(text)

        if lat is None or lon is None:
            return None, None

        return lat, lon

    def set_destination(self, instance):

        start_lat, start_lon = self.get_start_position()

        if start_lat is None or start_lon is None:
            self.show_popup(
                "Start nicht gefunden",
                "Bitte Start eingeben, z.B. Dortmund Hbf."
            )
            return

        end_text = self.destination_input.text.strip()

        if not end_text:
            self.show_popup("Route", "Bitte ein Ziel eingeben.")
            return

        end_lat, end_lon = self.find_destination(end_text)

        if end_lat is None or end_lon is None:
            self.show_popup(
                "Ziel nicht gefunden",
                "Ziel wurde nicht erkannt."
            )
            return

        distance = self.distance_km(start_lat, start_lon, end_lat, end_lon)

        if distance < 0.03:
            self.show_popup(
                "Route zu kurz",
                "Start und Ziel sind fast gleich."
            )
            return

        self.current_lat = start_lat
        self.current_lon = start_lon
        self.target_lat = end_lat
        self.target_lon = end_lon
        self.target_name = end_text

        self.route_points = self.get_osrm_route_points(
            start_lat,
            start_lon,
            end_lat,
            end_lon
        )

        if len(self.route_points) < 2:
            self.route_points = [(start_lat, start_lon), (end_lat, end_lon)]
            self.info_label.text = "Straßenroute nicht geladen.\nDirekte Route wird verwendet."

        self.route_index = 0
        self.route_total_distance_km = self.calculate_path_distance(self.route_points)

        if self.my_bike_marker:
            self.my_bike_marker.lat = start_lat
            self.my_bike_marker.lon = start_lon

        if self.target_marker is not None:
            self.mapview.remove_marker(self.target_marker)

        self.target_marker = create_marker(
            end_lat,
            end_lon,
            TARGET_MARKER
        )
        self.mapview.add_marker(self.target_marker)

        self.update_route_display()

        self.mapview.center_on(start_lat, start_lon)
        self.mapview.zoom = 14
        self.status_card.set_safe("Route gesetzt. Drücke STARTEN.")

    def get_osrm_route_points(self, start_lat, start_lon, end_lat, end_lon):
        profiles = ["car", "foot", "bike"]
        bases = [
            "https://router.project-osrm.org",
            "http://router.project-osrm.org"
        ]

        for base in bases:
            for profile in profiles:
                try:
                    url = (
                        f"{base}/route/v1/{profile}/"
                        f"{start_lon},{start_lat};{end_lon},{end_lat}"
                        f"?overview=full&geometries=geojson&steps=false&alternatives=false"
                    )

                    print(f"[OSRM] Versuche: {base} / {profile}")

                    req = urllib.request.Request(
                        url,
                        headers={"User-Agent": "BikeNET-WarnApp/1.0"}
                    )

                    with urllib.request.urlopen(req, timeout=15) as response:
                        raw = response.read().decode("utf-8")
                        data = json.loads(raw)

                    if data.get("code") != "Ok":
                        print(f"[OSRM] Nicht OK: {data.get('code')}")
                        continue

                    routes = data.get("routes", [])
                    if not routes:
                        continue

                    coordinates = routes[0].get("geometry", {}).get("coordinates", [])

                    if len(coordinates) < 2:
                        continue

                    points = [(lat, lon) for lon, lat in coordinates]
                    print(f"[OSRM] Route geladen: {len(points)} Punkte")
                    return points

                except Exception as e:
                    print(f"[OSRM] Fehler {profile}: {e}")

        print("[OSRM] Keine Online-Route geladen. Nutze Dortmund-Fallback-Route.")
        return self.get_dortmund_fallback_route(start_lat, start_lon, end_lat, end_lon)

    def get_dortmund_fallback_route(self, start_lat, start_lon, end_lat, end_lon):
        route = [
            (start_lat, start_lon),
            (51.48860, 7.42420),
            (51.48930, 7.42380),
            (51.49020, 7.42370),
            (51.49120, 7.42400),
            (51.49220, 7.42480),
            (51.49330, 7.42620),
            (51.49500, 7.42900),
            (51.49720, 7.43220),
            (51.49950, 7.43600),
            (51.50200, 7.44050),
            (51.50450, 7.44550),
            (51.50700, 7.45100),
            (51.50950, 7.45600),
            (51.51150, 7.46000),
            (end_lat, end_lon)
        ]

        filtered = []
        for lat, lon in route:
            if not filtered:
                filtered.append((lat, lon))
                continue

            last_lat, last_lon = filtered[-1]
            if self.distance_km(last_lat, last_lon, lat, lon) > 0.01:
                filtered.append((lat, lon))

        print(f"[ROUTE] Fallback-Route geladen: {len(filtered)} Punkte")
        return filtered


    def _get_usb_serial_driver(self):
        """Liefert Manager, Treiber und Gerät für das erste unterstützte USB-Gerät."""
        if platform != "android":
            return None, None, None

        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Context = autoclass("android.content.Context")
        UsbSerialProber = autoclass(
            "com.hoho.android.usbserial.driver.UsbSerialProber"
        )

        activity = PythonActivity.mActivity
        manager = activity.getSystemService(Context.USB_SERVICE)
        drivers = UsbSerialProber.getDefaultProber().findAllDrivers(manager)

        if drivers is None or drivers.size() == 0:
            return manager, None, None

        driver = drivers.get(0)
        return manager, driver, driver.getDevice()

    def request_usb_permission_and_start_service(self):
        """Fordert die USB-Berechtigung an und startet anschließend den Service."""
        if platform != "android":
            return

        try:
            manager, driver, device = self._get_usb_serial_driver()
            if driver is None or device is None:
                self.update_usb_status(False, "USB: ESP32 fehlt")
                self.show_popup(
                    "USB nicht gefunden",
                    "Verbinde den ESP32 über den OTG-Adapter und schließe "
                    "Serial USB Terminal vollständig.",
                )
                return

            self.usb_requested_device_id = int(device.getDeviceId())

            if manager.hasPermission(device):
                self.update_usb_status(False, "USB: wird geöffnet")
                self.start_bikenet_foreground_service()
                return

            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            BuildVersion = autoclass("android.os.Build$VERSION")
            Intent = autoclass("android.content.Intent")
            PendingIntent = autoclass("android.app.PendingIntent")

            activity = PythonActivity.mActivity
            intent = Intent(USB_PERMISSION_ACTION)
            intent.setPackage(activity.getPackageName())

            flags = PendingIntent.FLAG_UPDATE_CURRENT
            if BuildVersion.SDK_INT >= 23:
                flags |= PendingIntent.FLAG_IMMUTABLE

            pending_intent = PendingIntent.getBroadcast(
                activity, 24001, intent, flags
            )
            manager.requestPermission(device, pending_intent)

            self.update_usb_status(False, "USB: Freigabe nötig")
            self.usb_permission_deadline = time.time() + 30

            if self.usb_permission_event is not None:
                self.usb_permission_event.cancel()

            self.usb_permission_event = Clock.schedule_interval(
                self._wait_for_usb_permission, 0.5
            )

        except Exception as exc:
            print("[USB] Berechtigungsfehler:", exc)
            self.update_usb_status(False, "USB: Fehler")
            self.show_popup("USB-Fehler", str(exc))

    def _wait_for_usb_permission(self, dt):
        try:
            manager, driver, device = self._get_usb_serial_driver()
            if device is not None and manager.hasPermission(device):
                self.usb_permission_event = None
                self.update_usb_status(False, "USB: wird geöffnet")
                self.start_bikenet_foreground_service()
                return False

            if time.time() >= self.usb_permission_deadline:
                self.usb_permission_event = None
                self.update_usb_status(False, "USB: nicht erlaubt")
                self.show_popup(
                    "USB-Zugriff fehlt",
                    "Erlaube den USB-Zugriff im Android-Dialog und drücke "
                    "danach erneut STARTEN.",
                )
                return False

        except Exception as exc:
            print("[USB] Warten auf Berechtigung fehlgeschlagen:", exc)
            self.usb_permission_event = None
            return False

        return True

    def poll_usb_service_files(self, dt=None):
        """Liest USB-Status und Warnungen aus den vom Service geschriebenen Dateien."""
        try:
            base = get_bikenet_data_dir()

            status_path = os.path.join(base, "usb_status.json")
            if os.path.exists(status_path):
                with open(status_path, "r", encoding="utf-8") as handle:
                    status = json.load(handle)

                timestamp = float(status.get("timestamp", 0))
                if timestamp > self.last_usb_status_timestamp:
                    self.last_usb_status_timestamp = timestamp
                    self.update_usb_status(
                        bool(status.get("connected", False)),
                        str(status.get("text", "USB: unbekannt")),
                    )

            event_path = os.path.join(base, "usb_event.json")
            if not os.path.exists(event_path):
                return

            with open(event_path, "r", encoding="utf-8") as handle:
                event = json.load(handle)

            event_id = str(event.get("event_id", ""))
            if not event_id or event_id == self.last_usb_event_id:
                return

            self.last_usb_event_id = event_id
            if not self.ride_running:
                return

            danger = event.get("danger")
            if not isinstance(danger, dict):
                return

            source_text = str(event.get("source_text", "ESP32 USB"))
            # USB-Ereignisse werden bereits im Service über event_id und Payload
            # entprellt. Sie dürfen deshalb nicht durch den globalen Server-
            # Warnungs-Cooldown blockiert werden.

            # Der Service hat die Android-Benachrichtigung bereits gesendet.
            self.show_danger_on_map(
                danger,
                source_text,
                send_notification=False,
            )

        except (ValueError, OSError, json.JSONDecodeError):
            # Datei kann genau während eines Updates gelesen werden; nächster Poll versucht erneut.
            return
        except Exception as exc:
            print("[USB] Service-Datei konnte nicht gelesen werden:", exc)

    def stop_bikenet_foreground_service(self):
        if platform != "android":
            return

        try:
            from jnius import autoclass

            service = autoclass(
                "org.bikenet.bikenetwarnapp.ServiceBikenetservice"
            )
            activity = autoclass(
                "org.kivy.android.PythonActivity"
            ).mActivity
            service.stop(activity)
            self.service_started = False
            self.update_usb_status(False, "USB: gestoppt")
            print("[SERVICE] BikeNET USB-Service gestoppt.")
        except Exception as exc:
            print("[SERVICE] Fehler beim Stoppen des Services:", exc)

    def start_bikenet_foreground_service(self):
        if platform != "android":
            return

        try:
            from jnius import autoclass

            service = autoclass(
                "org.bikenet.bikenetwarnapp.ServiceBikenetservice"
            )
            activity = autoclass(
                "org.kivy.android.PythonActivity"
            ).mActivity

            argument = json.dumps(
                {
                    "server_url": SERVER_URL,
                    "bike_id": self.bike_id,
                    "lat": float(self.current_lat),
                    "lon": float(self.current_lon),
                    "share_warnings": bool(self.share_warnings_enabled),
                    "baudrate": USB_BAUDRATE,
                },
                ensure_ascii=False,
            )

            # Die 2-Argument-Variante ist die stabile p4a-Standardschnittstelle.
            service.start(activity, argument)
            self.service_started = True
            print("[SERVICE] BikeNET USB-Service gestartet.")

        except Exception as exc:
            self.service_started = False
            self.update_usb_status(False, "USB: Service-Fehler")
            print("[SERVICE] Foreground Service konnte nicht gestartet werden:", exc)
            self.show_popup("Service-Fehler", str(exc))

    def start_ride(self, instance):
        if self.target_lat is None or self.target_lon is None:
            self.show_popup(
                "Keine Route",
                "Bitte zuerst ein Ziel eingeben und auf PLANEN drücken.",
            )
            return

        if not self.route_points or len(self.route_points) < 2:
            self.show_popup("Keine Route", "Bitte Route erneut planen.")
            return

        self.ride_running = True
        self.status_card.set_running()
        self.route_index = 0
        self.last_warning_times.clear()
        self.last_any_warning_time = 0

        # Muss vor dem Start des Android-14-Foreground-Services geschrieben werden.
        bikenet_write_service_state(self, True)
        self.send_my_position_to_server()
        self.request_usb_permission_and_start_service()

        if self.move_event is not None:
            self.move_event.cancel()

        self.move_event = Clock.schedule_interval(
            self.move_bike_on_map, SIM_MOVE_INTERVAL_SECONDS
        )
        self.mapview.center_on(self.current_lat, self.current_lon)
        self.mapview.zoom = 16

    def stop_ride(self, instance):
        self.ride_running = False
        bikenet_write_service_state(self, False)
        self.hide_my_bike_on_server()

        if self.usb_permission_event is not None:
            self.usb_permission_event.cancel()
            self.usb_permission_event = None

        if self.move_event is not None:
            self.move_event.cancel()
            self.move_event = None

        self.status_card.set_safe("Fahrt gestoppt.")
        self.stop_bikenet_foreground_service()

    def move_bike_on_map(self, dt):
        if not self.ride_running:
            return

        if USE_PHONE_GPS and USE_GPS_DURING_RIDE and self.gps_ready:
            self.send_my_position_to_server()
            return

        if not self.route_points or len(self.route_points) < 2:
            return

        if self.route_index >= len(self.route_points) - 1:
            self.current_lat = self.target_lat
            self.current_lon = self.target_lon
            self.update_my_bike_position(self.current_lat, self.current_lon)

            self.status_card.set_arrived()
            self.ride_running = False
            bikenet_write_service_state(self, False)
            self.hide_my_bike_on_server()
            self.stop_bikenet_foreground_service()

            if self.move_event is not None:
                self.move_event.cancel()
                self.move_event = None

            return False

        meters_to_move = max(0.5, (SIM_SPEED_KMH * 1000 / 3600) * dt)

        while meters_to_move > 0 and self.route_index < len(self.route_points) - 1:
            next_lat, next_lon = self.route_points[self.route_index + 1]

            distance_m = self.distance_km(
                self.current_lat,
                self.current_lon,
                next_lat,
                next_lon
            ) * 1000

            if distance_m <= 0.5:
                self.current_lat = next_lat
                self.current_lon = next_lon
                self.route_index += 1
                continue

            if meters_to_move >= distance_m:
                self.current_lat = next_lat
                self.current_lon = next_lon
                self.route_index += 1
                meters_to_move -= distance_m
            else:
                ratio = meters_to_move / distance_m
                self.current_lat = self.current_lat + (next_lat - self.current_lat) * ratio
                self.current_lon = self.current_lon + (next_lon - self.current_lon) * ratio
                meters_to_move = 0

        self.update_my_bike_position(self.current_lat, self.current_lon)
        self.send_my_position_to_server()
        self.update_route_display()

        self.mapview.center_on(self.current_lat, self.current_lon)
        self.mapview.zoom = 16

    def update_my_bike_position(self, lat, lon):
        self.current_lat = lat
        self.current_lon = lon

        if self.my_bike_marker:
            self.my_bike_marker.lat = lat
            self.my_bike_marker.lon = lon

        bikenet_write_service_state(self, self.ride_running)
        self.update_route_display()

    def center_on_my_location(self, instance):
        if USE_PHONE_GPS and platform == "android" and not self.gps_ready:
            self.start_phone_gps()
            self.info_label.text = (
                "GPS wird gesucht.\n"
                "Bitte kurz warten, bis die echte Handyposition gefunden wurde."
            )
            return

        self.mapview.center_on(self.current_lat, self.current_lon)
        self.mapview.zoom = 16

        acc_text = ""
        if self.gps_accuracy is not None:
            acc_text = f" | Genauigkeit: ca. {self.gps_accuracy:.0f} m"

        self.info_label.text = (
            "Aktuelle GPS-Position:\n"
            f"{self.current_lat:.5f}, {self.current_lon:.5f}{acc_text}"
        )

    def find_destination(self, text):

        cleaned = text.lower().strip()

        if "," in cleaned:
            try:
                parts = cleaned.split(",")
                lat = float(parts[0].strip())
                lon = float(parts[1].strip())
                return lat, lon
            except Exception:
                return None, None

        if cleaned in DESTINATIONS:
            return DESTINATIONS[cleaned]

        for name, coords in DESTINATIONS.items():
            if cleaned in name or name in cleaned:
                return coords

        return self.geocode_germany(text)

    def geocode_germany(self, text):
        try:
            query = urllib.parse.quote(text)
            url = (
                "https://nominatim.openstreetmap.org/search"
                f"?format=json&limit=1&countrycodes=de&q={query}"
            )

            request = urllib.request.Request(
                url,
                headers={"User-Agent": "BikeNET-WarnApp/1.0"}
            )

            with urllib.request.urlopen(request, timeout=6) as response:
                data = json.loads(response.read().decode("utf-8"))

            if not data:
                return None, None

            lat = float(data[0]["lat"])
            lon = float(data[0]["lon"])
            return lat, lon

        except Exception as e:
            print(f"[GEOCODING] Fehler: {e}")
            return None, None

    def update_route_display(self):
        if self.target_lat is None or self.target_lon is None:
            self.info_label.text = "Bereit für die Fahrt\nGib ein Ziel ein und plane die Route."
            self.distance_card.set_value("-- km")
            self.direction_card.set_value("--")
            self.duration_card.set_value("-- min")
            return

        remaining_distance = self.get_remaining_route_distance()

        bearing = self.bearing_degrees(
            self.current_lat,
            self.current_lon,
            self.target_lat,
            self.target_lon
        )

        direction = self.compass_direction(bearing)
        remaining_minutes = self.estimate_minutes(remaining_distance)

        self.info_label.text = (
            f"Ziel: {self.target_name}\n"
            f"Rest: {remaining_distance:.1f} km | ca. {remaining_minutes} min"
        )

        self.distance_card.set_value(f"{remaining_distance:.1f}")
        self.direction_card.set_value(direction[:3].upper())
        self.duration_card.set_value(f"{remaining_minutes} min")

    def get_remaining_route_distance(self):
        if not self.route_points or len(self.route_points) < 2:
            return self.distance_km(
                self.current_lat,
                self.current_lon,
                self.target_lat,
                self.target_lon
            )

        if self.route_index >= len(self.route_points) - 1:
            return 0.0

        remaining = 0.0

        next_lat, next_lon = self.route_points[self.route_index + 1]
        remaining += self.distance_km(
            self.current_lat,
            self.current_lon,
            next_lat,
            next_lon
        )

        for i in range(self.route_index + 1, len(self.route_points) - 1):
            lat1, lon1 = self.route_points[i]
            lat2, lon2 = self.route_points[i + 1]
            remaining += self.distance_km(lat1, lon1, lat2, lon2)

        return remaining

    def calculate_path_distance(self, points):

        if not points or len(points) < 2:
            return 0.0

        total = 0.0
        for i in range(len(points) - 1):
            lat1, lon1 = points[i]
            lat2, lon2 = points[i + 1]
            total += self.distance_km(lat1, lon1, lat2, lon2)

        return total

    def estimate_minutes(self, distance_km):
        if distance_km <= 0.03:
            return 0

        minutes = (distance_km / SIM_SPEED_KMH) * 60
        return max(1, int(round(minutes)))

    def distance_km(self, lat1, lon1, lat2, lon2):
        r = 6371.0

        p1 = math.radians(lat1)
        p2 = math.radians(lat2)
        dp = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)

        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return r * c

    def bearing_degrees(self, lat1, lon1, lat2, lon2):
        p1 = math.radians(lat1)
        p2 = math.radians(lat2)
        dl = math.radians(lon2 - lon1)

        y = math.sin(dl) * math.cos(p2)
        x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)

        brng = math.degrees(math.atan2(y, x))
        return (brng + 360) % 360

    def compass_direction(self, degrees):
        directions = [
            "Norden",
            "Nordost",
            "Osten",
            "Südost",
            "Süden",
            "Südwest",
            "Westen",
            "Nordwest"
        ]

        index = round(degrees / 45) % 8
        return directions[index]

    def handle_server_warning(self, data):
        def update_ui(dt):
            if not self.ride_running:
                print("[APP] Server-Warnung ignoriert, weil keine aktive Fahrt läuft.")
                return

            danger_id = data.get("id")

            if danger_id is not None and danger_id == self.last_danger_id:
                return

            self.last_danger_id = danger_id

            if not self.is_warning_allowed(f"server_{data.get('type', 'unknown')}"):
                return

            self.show_danger_on_map(
                data, "Server", send_notification=not self.service_started
            )

        Clock.schedule_once(update_ui)

    def handle_bikes_update(self, bikes):
        def update_ui(dt):
            active_ids = set()

            for bike in bikes:
                bike_id = bike.get("bike_id")
                lat = bike.get("lat")
                lon = bike.get("lon")

                if not bike_id or lat is None or lon is None:
                    continue

                bike_id_text = str(bike_id)

                # Eigenes Fahrrad und Hintergrund-Service nicht doppelt anzeigen.
                if bike_id_text == str(self.bike_id):
                    continue

                if (
                    bike_id_text.startswith("bike_background")
                    or bike_id_text.startswith("bike_service")
                    or bike_id_text.startswith("service_bike")
                    or bike_id_text.startswith("bikenet_service")
                    or bike_id_text.endswith("_service")
                ):
                    continue

                active_ids.add(bike_id_text)

                if bike_id_text in self.bike_markers:
                    self.bike_markers[bike_id_text].lat = lat
                    self.bike_markers[bike_id_text].lon = lon
                else:
                    marker = create_marker(lat, lon, bike_marker_for_id(bike_id_text))
                    self.bike_markers[bike_id_text] = marker
                    self.mapview.add_marker(marker)

            # Alte fremde Fahrradmarker löschen.
            for old_id in list(self.bike_markers.keys()):
                if old_id not in active_ids:
                    try:
                        self.mapview.remove_marker(self.bike_markers[old_id])
                    except Exception:
                        pass
                    try:
                        del self.bike_markers[old_id]
                    except Exception:
                        pass

        Clock.schedule_once(update_ui)

    def is_warning_allowed(self, warning_key):
        now = time.time()

        if self.popup_is_open:
            return False

        if now - self.last_any_warning_time < self.warning_cooldown_seconds:
            return False

        last_time = self.last_warning_times.get(warning_key, 0)

        if now - last_time < self.warning_cooldown_seconds:
            return False

        self.last_warning_times[warning_key] = now
        self.last_any_warning_time = now
        return True

    def show_danger_on_map(self, data, source_text, send_notification=True):
        lat = data.get("lat", self.current_lat)
        lon = data.get("lon", self.current_lon)
        danger_type = data.get("type", "unknown")

        title = self.translate_danger_type(danger_type)

        self.status_card.set_warning(title, source_text)

        # Der Standard-MapView-Marker vermeidet auf einigen Android-Geräten
        # schwarze Rechtecke bei transparenten benutzerdefinierten PNGs.
        marker = MapMarker(lat=lat, lon=lon)
        marker.size_hint = (None, None)
        marker.size = (dp(24), dp(32))
        try:
            marker.anchor_x = 0.5
            marker.anchor_y = 0.0
        except Exception:
            pass
        self.mapview.add_marker(marker)
        self.danger_markers.append(marker)

        self.warning_count += 1
        self.warning_card.set_value(str(self.warning_count))

        self.mapview.center_on(lat, lon)
        self.mapview.zoom = 16

        if send_notification:
            send_bikenet_android_notification(
                "BikeNET Warnung",
                f"Achtung: {title} in der Nähe.",
            )

        self.show_popup(
            "Achtung",
            f"{title} in der Nähe."
        )

    def clear_map(self, instance):
        for marker in self.danger_markers:
            self.mapview.remove_marker(marker)

        self.danger_markers.clear()
        self.last_warning_times.clear()
        self.last_any_warning_time = 0
        self.warning_count = 0
        self.warning_card.set_value("0")
        self.status_card.set_safe("Route wählen und Fahrt starten.")

    def translate_danger_type(self, danger_type):
        translations = {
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

        return translations.get(danger_type, "Gefahr")

    def _auto_close_warning_popup(self, popup):
        try:
            if popup:
                popup.dismiss()
        except Exception:
            pass
        self.popup_is_open = False

    def show_popup(self, title, message):
        if self.popup_is_open:
            return

        self.popup_is_open = True

        content = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        message_label = Label(
            text=message,
            font_size="15sp",
            halign="center",
            valign="middle",
            color=WHITE
        )
        message_label.bind(size=message_label.setter("text_size"))
        content.add_widget(message_label)

        ok_button = Button(
            text="OK",
            size_hint_y=None,
            height=dp(45),
            background_normal="",
            background_color=ORANGE,
            color=WHITE,
            bold=True
        )
        content.add_widget(ok_button)

        popup = Popup(
            title=title,
            content=content,
            size_hint=(0.85, 0.30)
        )

        def close_popup(instance):
            self.popup_is_open = False
            popup.dismiss()

        ok_button.bind(on_press=close_popup)
        popup.bind(on_dismiss=lambda instance: setattr(self, "popup_is_open", False))
        popup.open()
        Clock.schedule_once(lambda dt: self._auto_close_warning_popup(popup), 5)

    def on_pause(self):
        if self.ride_running:
            bikenet_write_service_state(self, True)
            # Der Service wurde beim STARTEN bereits mit vorhandener USB-Freigabe gestartet.
            if not self.service_started:
                self.start_bikenet_foreground_service()
        print("[APP] BikeNET läuft im Hintergrund weiter.")
        return True

    def on_resume(self):
        print("[APP] BikeNET ist wieder im Vordergrund.")
        self.poll_usb_service_files(0)

if __name__ == "__main__":
    BikeNetApp().run()