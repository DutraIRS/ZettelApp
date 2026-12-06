package com.dutrairs.zettelapp.core

import android.content.ContentResolver
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import java.io.File

/**
 * AnkiDroid on the same phone, through its content provider, for Python's core.anki
 * (AnkiDroidSync calls these through Chaquopy, on the Python thread, never the main one).
 *
 * The provider's contract (FlashCardsContract): decks, note types ("models") with their card
 * templates, notes whose fields are joined by \u001f and tags by spaces, a search in Anki's
 * own syntax as the selection of a notes query, and pictures handed over by a content URI.
 * Every call needs AnkiDroid's READ_WRITE_DATABASE permission, asked for before a send.
 */
object AnkiDroid {
    const val PACKAGE = "com.ichi2.anki"
    const val PERMISSION = "com.ichi2.anki.permission.READ_WRITE_DATABASE"
    private const val AUTHORITY = "com.ichi2.anki.flashcards"
    private val NOTES = Uri.parse("content://$AUTHORITY/notes")
    private val MODELS = Uri.parse("content://$AUTHORITY/models")
    private val DECKS = Uri.parse("content://$AUTHORITY/decks")
    private val MEDIA = Uri.parse("content://$AUTHORITY/media")
    private const val CLOZE = 1 // a note type's "type" for cloze deletions

    private lateinit var app: Context
    private val resolver: ContentResolver get() = app.contentResolver

    fun init(context: Context) {
        app = context.applicationContext
    }

    fun installed(context: Context): Boolean =
        context.packageManager.resolveContentProvider(AUTHORITY, 0) != null

    fun permitted(context: Context): Boolean =
        ContextCompat.checkSelfPermission(context, PERMISSION) == PackageManager.PERMISSION_GRANTED

    /** The deck called [name], made if there is none; AnkiDroid's default deck if that fails. */
    @JvmStatic
    fun deck(name: String): Long {
        resolver.query(DECKS, null, null, null, null)?.use { c ->
            val names = c.getColumnIndexOrThrow("deck_name")
            val ids = c.getColumnIndexOrThrow("deck_id")
            while (c.moveToNext()) if (c.getString(names) == name) return c.getLong(ids)
        }
        val made = resolver.insert(DECKS, ContentValues().apply { put("deck_name", name) })
        return made?.lastPathSegment?.toLongOrNull() ?: 1L
    }

    /** The note type called [name], made with these fields and one card template if missing; -1 if it can't be. */
    @JvmStatic
    fun model(name: String, fields: String, css: String, card: String, qfmt: String, afmt: String, cloze: Boolean): Long {
        resolver.query(MODELS, null, null, null, null)?.use { c ->
            val names = c.getColumnIndexOrThrow("name")
            val ids = c.getColumnIndexOrThrow("_id")
            while (c.moveToNext()) if (c.getString(names) == name) return c.getLong(ids)
        }
        val values = ContentValues().apply {
            put("name", name)
            put("field_names", fields)
            put("num_cards", 1)
            put("css", css)
            put("sort_field_index", 0)
            put("type", if (cloze) CLOZE else 0)
        }
        val made = resolver.insert(MODELS, values) ?: return -1L
        val template = ContentValues().apply {
            put("card_template_name", card)
            put("question_format", qfmt)
            put("answer_format", afmt)
        }
        resolver.update(Uri.withAppendedPath(made, "templates/0"), template, null, null)
        return made.lastPathSegment?.toLongOrNull() ?: -1L
    }

    /** The first note an Anki search finds, or -1. */
    @JvmStatic
    fun find(query: String): Long =
        resolver.query(NOTES, arrayOf("_id"), query, null, null)?.use { if (it.moveToFirst()) it.getLong(0) else -1L } ?: -1L

    @JvmStatic
    fun exists(noteId: Long): Boolean = try {
        resolver.query(Uri.withAppendedPath(NOTES, noteId.toString()), arrayOf("_id"), null, null, null)
            ?.use { it.moveToFirst() } ?: false
    } catch (e: Exception) {
        false // AnkiDroid answers a note it no longer has with an error
    }

    /** A new note in [deck] (its cards moved there); its id, or -1. */
    @JvmStatic
    fun add(model: Long, deck: Long, fields: String, tags: String): Long {
        val values = ContentValues().apply {
            put("mid", model)
            put("flds", fields)
            put("tags", tags)
        }
        val note = resolver.insert(NOTES, values) ?: return -1L
        val cards = Uri.withAppendedPath(note, "cards")
        resolver.query(cards, null, null, null, null)?.use { c ->
            val ord = c.getColumnIndexOrThrow("ord")
            while (c.moveToNext()) {
                val moved = ContentValues().apply { put("deck_id", deck) }
                resolver.update(Uri.withAppendedPath(cards, c.getString(ord)), moved, null, null)
            }
        }
        return note.lastPathSegment?.toLongOrNull() ?: -1L
    }

    /** Replace a note's fields and tags; false if AnkiDroid has no such note. */
    @JvmStatic
    fun update(noteId: Long, fields: String, tags: String): Boolean {
        val values = ContentValues().apply {
            put("flds", fields)
            put("tags", tags)
        }
        return try {
            resolver.update(Uri.withAppendedPath(NOTES, noteId.toString()), values, null, null) > 0
        } catch (e: Exception) {
            false
        }
    }

    /**
     * Give AnkiDroid the picture at [path] (a vault asset): a copy in the cache, lent through the
     * app's FileProvider only while AnkiDroid copies it. The name AnkiDroid keeps it under, which
     * may differ from [name], or "" if it was refused.
     */
    @JvmStatic
    fun media(path: String, name: String): String {
        val folder = File(app.cacheDir, "anki-media").apply { mkdirs() }
        val copy = File(folder, name)
        File(path).copyTo(copy, overwrite = true)
        val uri = FileProvider.getUriForFile(app, "${app.packageName}.files", copy)
        app.grantUriPermission(PACKAGE, uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        return try {
            val values = ContentValues().apply {
                put("file_uri", uri.toString())
                put("preferred_name", name.substringBeforeLast('.').replace(' ', '_'))
            }
            resolver.insert(MEDIA, values)?.path?.removePrefix("/") ?: ""
        } finally {
            app.revokeUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            copy.delete()
        }
    }
}
