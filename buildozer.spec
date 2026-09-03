[app]
title = BikeNET WarnApp
package.name = bikenetwarnapp
package.domain = org.bikenet
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,txt,xml
services = bikenetservice:service.py:foreground:sticky:foregroundServiceType=connectedDevice
version = 1.2
requirements = python3,kivy==2.3.1,kivy_garden.mapview,openssl,pillow,python-socketio,websocket-client,requests,urllib3,plyer,pyjnius
orientation = portrait
fullscreen = 0
android.extra_manifest_xml = ./extra_manifest.xml
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION,POST_NOTIFICATIONS,VIBRATE,WAKE_LOCK,FOREGROUND_SERVICE,FOREGROUND_SERVICE_CONNECTED_DEVICE
android.gradle_dependencies = com.github.mik3y:usb-serial-for-android:3.10.0
android.add_gradle_repositories = maven { url 'https://jitpack.io' }
android.api = 35
android.minapi = 24
android.archs = arm64-v8a
android.allow_cleartext_traffic = True
android.debug_artifact = apk

[buildozer]
log_level = 2
warn_on_root = 0
p4a.branch = develop
android.ndk = 28c
