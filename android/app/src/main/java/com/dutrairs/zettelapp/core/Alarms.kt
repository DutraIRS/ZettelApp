package com.dutrairs.zettelapp.core

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.dutrairs.zettelapp.MainActivity
import com.dutrairs.zettelapp.R
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.time.OffsetDateTime

/** A note's alarm, as the core gives it: whose, what to show, and when (UTC ISO). */
@Serializable
data class NoteAlarm(val id: String, val title: String, val text: String = "", @SerialName("alarm") val at: String)

/**
 * A note's alarm as a notification, as the desktop's: scheduled with the system so it shows
 * even when the app is closed. The alarms scheduled are kept here as well, so that they can be
 * scheduled again after a restart without starting Python, and so that one shown by the
 * system is not shown a second time when the app finds it due.
 */
object Alarms {
    private const val CHANNEL = "alarms"
    private const val PREFS = "alarms"
    private const val SCHEDULED = "scheduled"
    private const val SHOWN = "shown"
    private const val LANGUAGE = "language" // the app's, for notifications shown while it is closed
    private const val WINDOW_MS = 10 * 60 * 1000L // when exact alarms are not allowed

    fun canNotify(context: Context): Boolean =
        Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

    private fun key(alarm: NoteAlarm) = "${alarm.id}@${alarm.at}"

    private fun millis(alarm: NoteAlarm): Long? = runCatching { OffsetDateTime.parse(alarm.at).toInstant().toEpochMilli() }.getOrNull()

    /** Schedule every alarm still to go off, in place of those scheduled before. */
    fun schedule(context: Context, alarms: List<NoteAlarm>) {
        val manager = context.getSystemService(AlarmManager::class.java) ?: return
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val before = runCatching { Json.decodeFromString<List<NoteAlarm>>(prefs.getString(SCHEDULED, "[]") ?: "[]") }.getOrDefault(emptyList())
        before.forEach { manager.cancel(pending(context, it)) }
        val now = System.currentTimeMillis()
        val future = alarms.filter { (millis(it) ?: 0) > now }
        val exact = Build.VERSION.SDK_INT < 31 || manager.canScheduleExactAlarms()
        for (alarm in future) {
            val at = millis(alarm) ?: continue
            val intent = pending(context, alarm)
            if (exact) manager.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, intent)
            else manager.setWindow(AlarmManager.RTC_WAKEUP, at, WINDOW_MS, intent)
        }
        // Shown keys of alarms no longer pending are forgotten: the list stays small.
        val keys = alarms.map(::key).toSet()
        val shown = prefs.getStringSet(SHOWN, emptySet()).orEmpty().filter { it in keys }.toSet()
        prefs.edit()
            .putString(SCHEDULED, Json.encodeToString(future))
            .putStringSet(SHOWN, shown)
            .putString(LANGUAGE, Tr.language)
            .apply()
    }

    /**
     * After a restart or an update the system has forgotten the alarms: those that came due
     * meanwhile (the phone was off) show now, the rest are scheduled again.
     */
    fun reschedule(context: Context) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val kept = runCatching { Json.decodeFromString<List<NoteAlarm>>(prefs.getString(SCHEDULED, "[]") ?: "[]") }.getOrDefault(emptyList())
        loadLanguage(context)
        val now = System.currentTimeMillis()
        showDue(context, kept.filter { alarm -> millis(alarm)?.let { it <= now } == true })
        schedule(context, kept) // keeps the shown keys of these, so the app does not show them again
    }

    /** Show the alarms the app found due, but not those the system has shown already. */
    fun showDue(context: Context, due: List<NoteAlarm>) {
        val shown = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getStringSet(SHOWN, emptySet()).orEmpty()
        due.filter { key(it) !in shown }.forEach { show(context, it) }
    }

    fun show(context: Context, alarm: NoteAlarm) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        prefs.edit().putStringSet(SHOWN, prefs.getStringSet(SHOWN, emptySet()).orEmpty() + key(alarm)).apply()
        if (!canNotify(context)) return
        loadLanguage(context)
        val manager = NotificationManagerCompat.from(context)
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL, tr("Alarms"), NotificationManager.IMPORTANCE_HIGH).apply {
                description = tr("Reminders set on notes")
            },
        )
        val open = PendingIntent.getActivity(
            context,
            alarm.id.hashCode(),
            Intent(Intent.ACTION_VIEW, Uri.parse("zettelapp://note/${alarm.id}"), context, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val notification = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(alarm.title)
            .setContentText(alarm.text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(alarm.text))
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(open)
            .setAutoCancel(true)
            .build()
        runCatching { manager.notify(alarm.id.hashCode(), notification) } // a permission taken back meanwhile
    }

    /** Started by the system for an alarm, the app has not read its language yet. */
    private fun loadLanguage(context: Context) {
        val saved = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(LANGUAGE, "en") ?: "en"
        if (Tr.language == "en" && saved != "en") runCatching { Tr.load(context, saved) }
    }

    private fun pending(context: Context, alarm: NoteAlarm): PendingIntent =
        PendingIntent.getBroadcast(
            context,
            alarm.id.hashCode(),
            Intent(context, AlarmReceiver::class.java).putExtra(AlarmReceiver.ALARM, Json.encodeToString(alarm)),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
}

/** The system's call when an alarm's time comes: its notification, with no need for Python. */
class AlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val alarm = intent.getStringExtra(ALARM)?.let { runCatching { Json.decodeFromString<NoteAlarm>(it) }.getOrNull() } ?: return
        Alarms.show(context, alarm)
    }

    companion object {
        const val ALARM = "alarm"
    }
}

/** Alarms are forgotten when the phone restarts or the app is updated: schedule them again. */
class AlarmRescheduler : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            Alarms.reschedule(context)
        }
    }
}
