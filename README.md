<div align="center">

# 🎮 NXDeck

**Un launcher estilo consola para Android, pensado para jugar con mando.**
Tarjetas grandes, dock inferior, menú flotante sobre cualquier app y tiempo de juego por título.

[![Build NXDeck APK](https://github.com/juanpablosala22-spec/NXDECK-1.0.0.0.1/actions/workflows/build.yml/badge.svg)](https://github.com/juanpablosala22-spec/NXDECK-1.0.0.0.1/actions/workflows/build.yml)
![Android](https://img.shields.io/badge/Android-7.0%2B-3DDC84?logo=android&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Kivy](https://img.shields.io/badge/Kivy-2.3.0-0A9EDC)
![Arquitectura](https://img.shields.io/badge/arch-arm64--v8a-555)
![Orientación](https://img.shields.io/badge/orientaci%C3%B3n-horizontal-blue)

</div>

---

## ✨ Características

| | |
|---|---|
| 🏠 **Pantalla principal tipo consola** | 5 apps a la vista, un cajón con **Todas las apps** y un dock con accesos rápidos. El tamaño de las tarjetas se regula en Ajustes. |
| 🎨 **Tres temas** | Switch, XMB (con fondo personalizable) y PS5. |
| 🛒 **Mini eShop** | Catálogo de 150 juegos y ports para Android, con buscador y carátulas. Solo enlaza a los proyectos y fichas oficiales. |
| 👤 **Perfiles y logros** | Nombre, descripción, foto y medallas según las horas jugadas. |
| 🖼️ **Álbum** | Muestra las capturas de pantalla del teléfono. |
| ✏️ **Nombres propios** | Renombrá cualquier juego con `X` o manteniendo apretada la tarjeta. |
| ✖️ **Cerrar juego** | Cartel para cerrar el último juego abierto (botón Start o `P`, y desde el menú flotante). |
| 🕹️ **Mandos** | Detección del mando, prueba de botones y sticks, y perfil de botones. |
| 🎮 **Pensado para mando** | Se maneja entero con cruceta, stick o teclado. También responde al toque. |
| 📲 **Importar apps instaladas** | Escanea el teléfono, buscás por nombre y elegís cuáles aparecen. También podés añadir una app escribiendo su paquete. |
| 🕘 **Recientes primero** | La última app que abrís pasa al primer lugar de la fila. |
| ⏱️ **Tiempo de juego** | Suma cuánto usaste cada app con las estadísticas de uso de Android y lo muestra al seleccionarla. |
| 🫧 **Menú flotante (overlay)** | Un botón ⌂ arrastrable que se superpone a cualquier app: hora, batería y temperatura, red, mando conectado, y controles de volumen y brillo. |
| 🔄 **Actualizaciones OTA** | Busca nuevas versiones en las *Releases* de GitHub y descarga el APK desde la app. |
| ⚙️ **Ajustes** | Pantalla y tema, sonido y volumen, rendimiento y modo de ejecución (Auto / PC / Android). |
| 🖥️ **Modo PC** | El mismo launcher corre en escritorio para desarrollar y probar sin compilar el APK. |

## 📸 Capturas

> Agregá tus capturas a `docs/` y reemplazá estas líneas:
>
> ```md
> ![Pantalla principal](docs/home.png)
> ![Menú flotante](docs/overlay.png)
> ```

## 📥 Instalación

1. Andá a la pestaña [**Releases**](../../releases) y descargá el último `.apk`.
2. Abrilo en tu teléfono y permití instalar desde esa fuente cuando Android lo pida.
3. Abrí NXDeck. Para usarlo como pantalla de inicio, elegilo cuando Android pregunte qué launcher usar.

**Requisitos:** Android 7.0 (API 24) o superior, procesador de 64 bits (arm64-v8a).

## 🕹️ Controles

| Acción | Teclado | Mando |
|---|---|---|
| Moverse | Flechas o `W` `A` `S` `D` | Cruceta o stick |
| Abrir app seleccionada | `Enter`, `Z` o `Espacio` | Botón A |
| Saltar 3 tarjetas | `Q` / `E` | LB / RB |
| Importar apps | `Y` | Botón Y |
| Renombrar juego | `X` | Botón X |
| Cerrar el juego abierto | `P` | Start |
| Subir al contenido desde el dock | `Esc` | Botón B |

> Los nombres de los botones corresponden a un mando con mapeo tipo Xbox.

## 🫧 Menú flotante

Activalo en **Ajustes → Menú Flotante (Overlay)**. La primera vez te lleva a conceder el permiso de superposición y, al volver, se inicia solo.

- **Botón ⌂**: tocalo para abrir el menú y arrastralo para moverlo. Tocar fuera del menú lo cierra.
- **Información en vivo**: hora, batería (con estado de carga), temperatura, tipo de red y mando conectado.
- **Controles**: volumen y brillo con botones − y +. El brillo necesita el permiso de *Modificar ajustes del sistema* (hay un botón en Ajustes para pedirlo).
- **Cerrar el juego** abierto desde el launcher. Android puede no cerrarlo del todo; con root se fuerza el cierre.
- **Volver al launcher** o **cerrar el overlay** desde el mismo menú.
- Si algo falla, **Ajustes → Menú Flotante → Ver diagnóstico** muestra el registro del servicio.

## ⏱️ Tiempo de juego

1. Entrá a **Ajustes → Sistema y Rendimiento** y tocá **Activar tiempo de juego (permiso de uso)**.
2. En la pantalla de Android, activá el acceso para NXDeck y volvé al launcher.
3. Al seleccionar una app vas a ver cuánto tiempo la usaste.

Cuenta solo el tiempo con la app en primer plano y con la pantalla encendida. Al activarlo importa los últimos 7 días que Android tenga registrados. Se puede poner en cero desde el mismo menú de Ajustes.

## 🔐 Permisos

| Permiso | Para qué se usa |
|---|---|
| `INTERNET` | Clima, carátulas del eShop y actualizaciones. |
| `ACCESS_NETWORK_STATE` | Mostrar el tipo de red en el menú flotante. |
| `READ/WRITE_EXTERNAL_STORAGE` y `READ_MEDIA_IMAGES` | Fotos de perfil, fondo XMB y capturas del Álbum. |
| `KILL_BACKGROUND_PROCESSES` | Cerrar el juego abierto. |
| `QUERY_ALL_PACKAGES` | Listar las apps instaladas para importarlas. |
| `SYSTEM_ALERT_WINDOW` | Dibujar el menú flotante sobre otras apps. |
| `FOREGROUND_SERVICE` y `POST_NOTIFICATIONS` | Mantener vivo el servicio del menú flotante y mostrar su notificación. |
| `WRITE_SETTINGS` | Cambiar el brillo desde el menú flotante. |
| `PACKAGE_USAGE_STATS` | Calcular el tiempo de juego. |
| `REQUEST_INSTALL_PACKAGES` | Abrir el instalador al actualizar la app. |

Los permisos especiales (superposición, brillo y estadísticas de uso) los concedés vos desde la configuración de Android; nada se activa solo.

## 🔄 Actualizaciones (OTA)

NXDeck consulta la última *Release* de este repositorio, compara su tag con la versión interna y descarga el `.apk` adjunto. Se usa desde **Ajustes → Acerca de → Buscar actualizaciones (OTA)**.

Cada `push` a `main` o `master` compila el APK, le pone la versión `0.8.N` (N es el número de corrida de Actions) y publica la release sola. No hace falta editar la versión a mano.

### Firma estable (una sola vez)

Android solo actualiza encima si los APK están firmados con la misma clave. Generala así:

```bash
keytool -genkeypair -v -keystore debug.keystore -alias androiddebugkey \
  -storepass android -keypass android -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Android Debug,O=Android,C=US"
base64 -w0 debug.keystore
```

Guardá la salida en **Settings → Secrets and variables → Actions** como `DEBUG_KEYSTORE_B64`. Conservá una copia de `debug.keystore` y **no la subas al repositorio**. Sin ese secret la compilación falla.

La primera vez hay que desinstalar la app vieja e instalar la nueva.

## 🛠️ Compilar

### Con GitHub Actions (recomendado)

Cada `push` a `main` o `master` ejecuta [`build.yml`](.github/workflows/build.yml), que compila un APK de debug y lo sube como artifact **NXDeck-debug-apk**. Lo bajás desde la pestaña **Actions**, dentro de la corrida (viene en un `.zip`).

### En tu máquina

Necesitás Linux (o WSL), Python 3.11 y Java 17.

```bash
pip install "buildozer==1.5.0" "cython==0.29.36" virtualenv
buildozer -v android debug
```

El APK queda en `bin/`. La primera compilación descarga el SDK y el NDK y tarda bastante.

### En PC (para desarrollo)

```bash
pip install kivy==2.3.0
python main.py
```

En PC el launcher arranca en modo escritorio; las funciones propias de Android (importar apps, menú flotante, tiempo de juego) solo andan en el teléfono.

## 🗂️ Estructura

```
.
├── main.py              # Launcher: pantallas, ajustes, importar apps, OTA
├── overlay_service.py   # Servicio del menú flotante (vistas nativas de Android)
├── eshop_data.py        # Catálogo del mini eShop
├── android/             # Recursos XML de Android (filepaths)
├── buildozer.spec       # Configuración de build, permisos y servicio
├── extra_manifest.xml   # <queries> para ver las apps instaladas en Android 11+
├── intent_filters.xml   # Permite elegir NXDeck como launcher
├── assets/              # Íconos y sonidos
└── .github/workflows/   # Compilación automática del APK
```

## 🧭 Ideas a futuro

- Favoritos fijos.
- Botón de captura de pantalla en el menú flotante.
- Carpetas o categorías, y reordenar u ocultar apps.
- Combinación de botones del mando para abrir el menú flotante.
- Accesos a apps de streaming (Moonlight, Steam Link, PS Remote Play).
- Exportar e importar la configuración.

## ⚖️ Aviso

NXDeck es un proyecto personal y de hobby. No está afiliado, asociado ni respaldado por ninguna empresa de consolas o videojuegos; todos los nombres y marcas pertenecen a sus respectivos dueños. No incluye ni distribuye juegos, ROMs ni BIOS.

## 📄 Licencia

Pendiente de definir. Si querés que otras personas puedan usar o modificar el código, agregá un archivo `LICENSE` (por ejemplo MIT).
