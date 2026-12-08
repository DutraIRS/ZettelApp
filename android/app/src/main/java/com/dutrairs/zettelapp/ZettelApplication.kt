package com.dutrairs.zettelapp

import android.app.Application
import com.dutrairs.zettelapp.core.AnkiDroid
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.Secrets

/** Starts Python as soon as the process does: its first start costs a second or more. */
class ZettelApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        Secrets.init(this)
        AnkiDroid.init(this)
        Core.warmUp(this)
    }
}
