package com.dutrairs.zettelapp

import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.DisposableEffect
import androidx.core.content.IntentCompat
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Root
import com.dutrairs.zettelapp.ui.theme.ThemeMode
import com.dutrairs.zettelapp.ui.theme.ZettelTheme

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        val splash = installSplashScreen()
        super.onCreate(savedInstanceState)
        // Until Python has started and the vault is open: a second or two the first time.
        splash.setKeepOnScreenCondition { vm.info == null && vm.startError == null }
        enableEdgeToEdge()
        setContent {
            val dark = when (vm.themeMode) {
                ThemeMode.LIGHT -> false
                ThemeMode.DARK, ThemeMode.BLACK, ThemeMode.CONTRAST -> true
                else -> isSystemInDarkTheme()
            }
            // The bars' icons follow the app's theme, which may differ from the system's.
            DisposableEffect(dark) {
                enableEdgeToEdge(
                    statusBarStyle = SystemBarStyle.auto(Color.TRANSPARENT, Color.TRANSPARENT) { dark },
                    navigationBarStyle = SystemBarStyle.auto(LIGHT_SCRIM, DARK_SCRIM) { dark },
                )
                onDispose {}
            }
            ZettelTheme(vm.themeMode, vm.wallpaperColors, vm.themeColours) {
                Root(vm)
            }
        }
        if (savedInstanceState == null) handle(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handle(intent)
    }

    private fun handle(intent: Intent?) {
        intent ?: return
        val twoPane = resources.configuration.screenWidthDp >= 840
        when (intent.action) {
            Intent.ACTION_VIEW -> {
                val uri = intent.data ?: return
                // A Markdown file opened from another app comes in as a new note; zettelapp://
                // links open the note they name.
                if (fromAnotherApp(uri)) vm.importFile(uri, twoPane, open = true) else vm.handleDeepLink(uri, twoPane)
            }
            Intent.ACTION_SEND -> {
                val uri = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java) ?: return
                if (fromAnotherApp(uri)) vm.importFile(uri, twoPane, open = true)
            }
        }
    }

    /** Only what another app lends may come in: a file: address, or one of this app's own provider,
     * would have the app read its private files for whoever sent it. */
    private fun fromAnotherApp(uri: Uri): Boolean =
        uri.scheme == "content" && uri.host?.startsWith(packageName) == false // host: with no "10@" of a user before it

    /** The app may be killed in the background without warning: save every open note now. */
    override fun onStop() {
        if (isChangingConfigurations) vm.flushAll() else vm.finishTitles() // a rotation is not leaving
        vm.syncNow(leaving = true) // what was written here reaches the synced folder
        vm.wifi.pause() // the last edits go to the devices in reach; then quiet on the network
        vm.checkAlarms() // alarms that came with a sync are scheduled before the app may be killed
        super.onStop()
    }

    override fun onStart() {
        super.onStart()
        vm.wifi.resume()
        vm.checkAlarms() // any that came due while the app was away
    }

    private companion object {
        // The scrims Android draws behind three-button navigation (gesture navigation has none).
        val LIGHT_SCRIM = Color.argb(0xE6, 0xFF, 0xFF, 0xFF)
        val DARK_SCRIM = Color.argb(0x80, 0x1B, 0x1B, 0x1B)
    }
}
