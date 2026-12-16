"""Suma a la app el servicio de accesibilidad de NXDeck antes de que Gradle arme el APK."""
from pathlib import Path

JAVA = '''package org.nxdeck.nxdeck;

import android.accessibilityservice.AccessibilityService;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Build;
import android.view.KeyEvent;
import android.view.accessibility.AccessibilityEvent;

public class NxAccessService extends AccessibilityService {
    private boolean l3, r3;

    private final BroadcastReceiver receiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (Build.VERSION.SDK_INT >= 28) {
                performGlobalAction(9); // GLOBAL_ACTION_TAKE_SCREENSHOT
            }
        }
    };

    @Override
    protected void onServiceConnected() {
        IntentFilter filter = new IntentFilter("org.nxdeck.SCREENSHOT");
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(receiver, filter, 4); // RECEIVER_NOT_EXPORTED
        } else {
            registerReceiver(receiver, filter);
        }
    }

    @Override
    protected boolean onKeyEvent(KeyEvent event) {
        int code = event.getKeyCode();
        boolean down = event.getAction() == KeyEvent.ACTION_DOWN;
        if (code == KeyEvent.KEYCODE_BUTTON_THUMBL) l3 = down;
        if (code == KeyEvent.KEYCODE_BUTTON_THUMBR) r3 = down;
        boolean stick = code == KeyEvent.KEYCODE_BUTTON_THUMBL || code == KeyEvent.KEYCODE_BUTTON_THUMBR;
        if (stick && down && l3 && r3 && event.getRepeatCount() == 0) {
            sendBroadcast(new Intent("org.nxdeck.TOGGLE_MENU").setPackage(getPackageName()));
        }
        return false; // los botones siguen llegando al juego
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) { }

    @Override
    public void onInterrupt() { }

    @Override
    public void onDestroy() {
        try { unregisterReceiver(receiver); } catch (IllegalArgumentException ignored) { }
        super.onDestroy();
    }
}
'''

CONFIG = '''<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:accessibilityFlags="flagRequestFilterKeyEvents"
    android:canRequestFilterKeyEvents="true" />
'''

SERVICE = '''    <service android:name="org.nxdeck.nxdeck.NxAccessService"
            android:label="NXDeck: atajo y capturas"
            android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"
            android:exported="true">
            <intent-filter>
                <action android:name="android.accessibilityservice.AccessibilityService" />
            </intent-filter>
            <meta-data android:name="android.accessibilityservice" android:resource="@xml/nx_access" />
        </service>
    </application>'''


def after_apk_build(toolchain):
    main = Path(toolchain._dist.dist_dir) / "src" / "main"
    for path, text in ((main / "java/org/nxdeck/nxdeck/NxAccessService.java", JAVA),
                       (main / "res/xml/nx_access.xml", CONFIG)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    manifest = main / "AndroidManifest.xml"
    xml = manifest.read_text(encoding="utf-8")
    if "NxAccessService" not in xml:
        if "</application>" not in xml:
            raise RuntimeError("No se encontró </application> en el manifest")
        manifest.write_text(xml.replace("</application>", SERVICE, 1), encoding="utf-8")
    print("NXDeck: servicio de accesibilidad agregado")
