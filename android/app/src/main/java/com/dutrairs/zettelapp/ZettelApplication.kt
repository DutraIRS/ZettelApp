package com.dutrairs.zettelapp

import android.app.Application
import com.dutrairs.zettelapp.core.Core

/** Starts Python as soon as the process does: its first start costs a second or more. */
class ZettelApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        Core.warmUp(this)
    }
}
