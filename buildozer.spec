[app]
title = NXDeck
package.name = nxdeck
package.domain = org.nxdeck
version = 0.5.0

source.dir = .
source.include_exts = py,png,jpg,jpeg,wav,json,kv,ttf
source.exclude_dirs = .venv,venv_kivy,.git,.github,bin,.buildozer,__pycache__
source.exclude_patterns = *.pyc,*.zip

# pyjnius y android: main.py los usa (apps instaladas, bateria, pantalla completa)
requirements = python3,kivy==2.3.0,pyjnius,android,openssl,certifi

orientation = landscape-reverse
fullscreen = 1
icon.filename = %(source.dir)s/assets/app_icon.png
presplash.color = #EBEBEB

# QUERY_ALL_PACKAGES y REQUEST_INSTALL_PACKAGES necesarios para listar y actualizar apps
android.permissions = INTERNET,ACCESS_NETWORK_STATE,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,REQUEST_INSTALL_PACKAGES,QUERY_ALL_PACKAGES,SYSTEM_ALERT_WINDOW,FOREGROUND_SERVICE,POST_NOTIFICATIONS,WRITE_SETTINGS,PACKAGE_USAGE_STATS,KILL_BACKGROUND_PROCESSES,READ_MEDIA_IMAGES
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True

# Servicio del menu flotante (clase: org.nxdeck.nxdeck.ServiceOverlay)
services = Overlay:overlay_service.py:foreground

# Lo hace elegible como launcher (boton Home)
android.manifest.intent_filters = intent_filters.xml
android.manifest.launch_mode = singleTask

# <queries> para que Android 11+ deje ver las apps lanzables
android.extra_manifest_xml = extra_manifest.xml

p4a.branch = v2024.01.21

# agrega el servicio de accesibilidad (atajo L3+R3 y capturas)
p4a.hook = p4a_hook.py

[buildozer]
log_level = 2
warn_on_root = 1