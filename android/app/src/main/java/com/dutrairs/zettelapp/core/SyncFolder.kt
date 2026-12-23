package com.dutrairs.zettelapp.core

import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.DocumentsContract.Document
import java.io.File

/**
 * The folder the user keeps synchronised (Syncthing, Nextcloud, Drive…), picked with the
 * Storage Access Framework. Python can't open content:// addresses, so a round goes through a
 * staging folder in the app's storage: [copyIn] brings the folder's logs there, Python runs the
 * round on them (core.sync), and [copyOut] puts back this device's log and the pictures each
 * side lacks. A log only ever grows, so each side takes the longer copy and nothing is lost if
 * a copy is interrupted.
 *
 * The layout is the desktop's: `.zettelapp-sync/<vault>-<device>.zsync` and
 * `.zettelapp-sync/assets/<picture>`.
 */
class SyncFolder(private val context: Context, val tree: Uri) {
    private val resolver: ContentResolver get() = context.contentResolver
    val staging: File = File(context.filesDir, "sync-staging")
    private val stagedLogs: File = File(staging, SYNC_DIR)

    private data class Entry(val id: String, val name: String, val size: Long, val folder: Boolean)

    /** The folder's name, as the file picker shows it. */
    fun name(): String = runCatching {
        val doc = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        resolver.query(doc, arrayOf(Document.COLUMN_DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        }
    }.getOrNull() ?: tree.lastPathSegment?.substringAfterLast(':') ?: ""

    /** Whether the app may still read and write the folder (the user can take that back). */
    fun reachable(): Boolean = runCatching { children(DocumentsContract.getTreeDocumentId(tree)); true }.getOrDefault(false)

    private fun children(parent: String): List<Entry> {
        val uri = DocumentsContract.buildChildDocumentsUriUsingTree(tree, parent)
        val columns = arrayOf(Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_SIZE, Document.COLUMN_MIME_TYPE)
        val found = mutableListOf<Entry>()
        resolver.query(uri, columns, null, null, null)?.use { c ->
            while (c.moveToNext()) {
                val size = if (c.isNull(2)) 0L else c.getLong(2)
                found += Entry(c.getString(0), c.getString(1) ?: "", size, c.getString(3) == Document.MIME_TYPE_DIR)
            }
        } ?: throw IllegalStateException("The synced folder can't be read.")
        return found
    }

    private fun document(id: String): Uri = DocumentsContract.buildDocumentUriUsingTree(tree, id)

    /** The subfolder [name] of [parent], made if [create] and missing. */
    private fun folder(parent: String, name: String, create: Boolean): String? {
        children(parent).firstOrNull { it.folder && it.name == name }?.let { return it.id }
        if (!create) return null
        val made = DocumentsContract.createDocument(resolver, document(parent), Document.MIME_TYPE_DIR, name)
            ?: throw IllegalStateException("The synced folder can't be written to.")
        return DocumentsContract.getDocumentId(made)
    }

    private fun logsFolder(create: Boolean): String? = folder(DocumentsContract.getTreeDocumentId(tree), SYNC_DIR, create)

    /** Bring every log of the folder that is longer there than here into the staging folder. */
    fun copyIn() {
        stagedLogs.mkdirs()
        val logs = logsFolder(create = false) ?: return
        for (entry in children(logs)) {
            if (entry.folder || !entry.name.endsWith(LOG_SUFFIX) || !safe(entry.name)) continue
            val staged = File(stagedLogs, entry.name)
            if (staged.exists() && staged.length() >= entry.size) continue
            copy(document(entry.id), staged)
        }
    }

    /**
     * Put this device's log back if it grew, send the pictures in [have] the folder lacks (from
     * [assets]), and stage the ones in [need] the folder has. Returns the staged ones: the core
     * checks what they hold before the vault takes them (sync_pictures).
     */
    fun copyOut(ownLog: String, have: List<String>, need: List<String>, assets: File): List<String> {
        val staged = File(stagedLogs, ownLog)
        val sending = staged.isFile && safe(ownLog)
        if (!sending && need.isEmpty() && have.isEmpty()) return emptyList()
        val logs = logsFolder(create = sending || have.isNotEmpty()) ?: return emptyList()
        val present = children(logs)
        if (sending) {
            val there = present.firstOrNull { !it.folder && it.name == ownLog }
            if (there == null || there.size < staged.length()) {
                val target = there?.let { document(it.id) }
                    ?: DocumentsContract.createDocument(resolver, document(logs), "application/octet-stream", ownLog)
                    ?: throw IllegalStateException("The synced folder can't be written to.")
                resolver.openOutputStream(target, "wt")?.use { out -> staged.inputStream().use { it.copyTo(out) } }
            }
        }
        val pictures = folder(logs, PICTURES_DIR, create = have.isNotEmpty()) ?: return emptyList()
        val shared = children(pictures).filter { !it.folder && safe(it.name) }.associateBy { it.name }
        for (name in have) {
            if (name in shared || !safe(name)) continue
            val source = File(assets, name).takeIf { it.isFile } ?: continue
            val made = DocumentsContract.createDocument(resolver, document(pictures), mime(name), name) ?: continue
            resolver.openOutputStream(made, "w")?.use { out -> source.inputStream().use { it.copyTo(out) } }
        }
        val stagedPictures = File(stagedLogs, PICTURES_DIR).apply { mkdirs() }
        val coming = need.filter { name -> shared[name]?.let { it.size <= MAX_PICTURE_BYTES } == true }
        for (name in coming) copy(document(shared.getValue(name).id), File(stagedPictures, name))
        return coming
    }

    /** Copy under a temporary name, so a half-copied file is never taken for a whole one. */
    private fun copy(source: Uri, target: File) {
        val part = File(target.parentFile, target.name + ".part")
        resolver.openInputStream(source)?.use { input -> part.outputStream().use { input.copyTo(it) } }
            ?: throw IllegalStateException("The synced folder can't be read.")
        if (!part.renameTo(target)) {
            target.delete()
            part.renameTo(target)
        }
    }

    /** Forget the staged logs: another folder, or no folder at all. */
    fun clearStaging() {
        staging.deleteRecursively()
    }

    companion object {
        const val SYNC_DIR = ".zettelapp-sync"
        private const val PICTURES_DIR = "assets"
        private const val LOG_SUFFIX = ".zsync"
        private const val MAX_PICTURE_BYTES = 25L * 1024 * 1024 // core/security.py's MAX_IMAGE_BYTES
        private val SAFE_NAME = Regex("""[A-Za-z0-9][A-Za-z0-9._-]{0,120}""")

        private fun safe(name: String) = SAFE_NAME.matches(name) && ".." !in name

        private fun mime(name: String) = when (name.substringAfterLast('.').lowercase()) {
            "png" -> "image/png"
            "jpg", "jpeg" -> "image/jpeg"
            "gif" -> "image/gif"
            "webp" -> "image/webp"
            "bmp" -> "image/bmp"
            else -> "application/octet-stream"
        }

        /** Keep the right to the picked folder across restarts. */
        fun remember(context: Context, tree: Uri) {
            val flags = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            context.contentResolver.takePersistableUriPermission(tree, flags)
        }

        fun forget(context: Context, tree: Uri) {
            val flags = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            runCatching { context.contentResolver.releasePersistableUriPermission(tree, flags) }
        }
    }
}
