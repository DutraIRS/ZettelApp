package com.dutrairs.zettelapp

import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.DisposableEffect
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
            ZettelTheme(vm.themeMode, vm.wallpaperColors) {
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
        val uri = intent?.data ?: return
        if (intent.action == Intent.ACTION_VIEW) vm.handleDeepLink(uri, twoPane = resources.configuration.screenWidthDp >= 840)
    }

    /** The app may be killed in the background without warning: save every open note now. */
    override fun onStop() {
        vm.flushAll()
        super.onStop()
    }

    private companion object {
        // The scrims Android draws behind three-button navigation (gesture navigation has none).
        val LIGHT_SCRIM = Color.argb(0xE6, 0xFF, 0xFF, 0xFF)
        val DARK_SCRIM = Color.argb(0x80, 0x1B, 0x1B, 0x1B)
    }
}
