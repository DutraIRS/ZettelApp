package com.dutrairs.zettelapp.core

import android.content.Context
import android.util.Log
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.serializer

/** A failure the core reported, already translated for the user. */
class CoreException(message: String, val isBug: Boolean = false) : Exception(message)

/**
 * The bridge to ZettelApp's Python core (zettelapp/mobile.py), run by Chaquopy.
 *
 * Every call runs on one thread: the vault's SQLite connection may only be used from the
 * thread that opened it. Calls that save what the user typed ([first]) go ahead of those
 * waiting their turn, such as the note list and a note's details refreshed after each
 * autosave, so a save never queues behind them. Arguments go to Python as one JSON string and
 * the answer comes back as one, so a call crosses the JNI boundary once whatever its size.
 */
object Core {
    val json = Json { ignoreUnknownKeys = true; explicitNulls = false; encodeDefaults = true }

    private val thread = PythonThread()
    val dispatcher = thread.executor(urgent = false).asCoroutineDispatcher()
    private val urgent = thread.executor(urgent = true).asCoroutineDispatcher()
    private val scope = CoroutineScope(SupervisorJob() + dispatcher)
    private val ready = CompletableDeferred<PyObject>()

    /** Start Python and import the facade on the Python thread, without blocking the caller. */
    fun warmUp(context: Context) {
        val app = context.applicationContext
        scope.launch {
            runCatching {
                val begun = System.nanoTime()
                if (!Python.isStarted()) Python.start(AndroidPlatform(app))
                val python = Python.getInstance()
                val started = System.nanoTime()
                python.getModule("zettelapp.androidintegration")
                    .callAttr("bootstrap", app.filesDir.absolutePath, app.cacheDir.absolutePath, null)
                python.getModule("zettelapp.mobile").also {
                    Log.i(TAG, "Python started in ${ms(started - begun)} ms, the core imported in ${ms(System.nanoTime() - started)} ms")
                }
            }.onSuccess { ready.complete(it) }.onFailure {
                Log.e(TAG, "Python did not start", it)
                ready.completeExceptionally(it)
            }
        }
    }

    /**
     * Call a facade method; [args] become its keyword arguments. Throws [CoreException].
     * A [first] call runs before the calls still waiting, after the one running now.
     */
    suspend fun <T> call(
        method: String,
        args: Map<String, Any?>,
        result: KSerializer<T>,
        first: Boolean = false,
    ): T =
        withContext(if (first) urgent else dispatcher) {
            val mobile = ready.await()
            val begun = System.nanoTime()
            val answer = mobile.callAttr("call", method, encode(args)).toString()
            val took = ms(System.nanoTime() - begun)
            if (took >= SLOW_MS) Log.i(TAG, "$method took $took ms")
            val obj = json.parseToJsonElement(answer).jsonObject
            obj["error"]?.let { error ->
                val bug = obj["bug"]?.jsonPrimitive?.booleanOrNull ?: false
                if (bug) Log.e(TAG, "$method: ${error.jsonPrimitive.content}")
                throw CoreException(error.jsonPrimitive.contentOrNull ?: "?", bug)
            }
            json.decodeFromJsonElement(result, obj["ok"] ?: JsonPrimitive(null as String?))
        }

    suspend inline fun <reified T> call(method: String, vararg args: Pair<String, Any?>): T =
        call(method, args.toMap(), serializer<T>())

    /** [call] for a save of what the user typed: it goes ahead of the calls waiting their turn. */
    suspend inline fun <reified T> first(method: String, vararg args: Pair<String, Any?>): T =
        call(method, args.toMap(), serializer<T>(), first = true)

    /**
     * [ask] runs when a paired device syncs with this phone's Wi-Fi server, on the server's
     * thread: it must soon call `wifi_merge_logs`, which only [dispatcher]'s thread may.
     */
    suspend fun onWifiRound(ask: Runnable) {
        withContext(dispatcher) { ready.await().callAttr("wifi_listener", ask) }
    }

    private fun encode(args: Map<String, Any?>): String = toJson(args).toString()

    private fun toJson(value: Any?): JsonElement = when (value) {
        null -> JsonPrimitive(null as String?)
        is JsonElement -> value
        is String -> JsonPrimitive(value)
        is Number -> JsonPrimitive(value)
        is Boolean -> JsonPrimitive(value)
        is Map<*, *> -> JsonObject(value.entries.associate { (k, v) -> k.toString() to toJson(v) })
        is Iterable<*> -> kotlinx.serialization.json.JsonArray(value.map(::toJson))
        is Array<*> -> kotlinx.serialization.json.JsonArray(value.map(::toJson))
        else -> JsonPrimitive(value.toString())
    }

    private fun ms(nanos: Long) = nanos / 1_000_000

    private const val TAG = "ZettelCore"
    private const val SLOW_MS = 150
}

/** A JSON value from a settings map as a Kotlin value. */
fun JsonElement?.asStringOr(default: String): String =
    (this as? JsonPrimitive)?.contentOrNull ?: default

fun JsonElement?.asBoolOr(default: Boolean): Boolean =
    (this as? JsonPrimitive)?.let { runCatching { it.boolean }.getOrNull() } ?: default
