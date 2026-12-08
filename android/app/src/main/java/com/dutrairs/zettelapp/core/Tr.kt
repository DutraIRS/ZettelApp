package com.dutrairs.zettelapp.core

import android.content.Context
import android.util.Log
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject

/**
 * The interface language, from the same catalogs as the desktop app
 * (zettelapp/resources/locales/<code>.json, bundled as assets by the build).
 *
 * Text is written in English and looked up by that text, as `_()` does in Python, so a string
 * both apps use is translated once. `{name}` placeholders are filled after the lookup, so
 * translators can move them. tools/i18n.py collects the strings passed to [tr] and [trn].
 */
object Tr {
    @Volatile private var catalog: Map<String, List<String>> = emptyMap()
    @Volatile var language: String = "en"
        private set

    val rightToLeft: Boolean get() = language == "ar"

    val languages = linkedMapOf(
        "en" to "English",
        "es" to "Español",
        "pt_BR" to "Português (Brasil)",
        "fr" to "Français",
        "de" to "Deutsch",
        "it" to "Italiano",
        "ru" to "Русский",
        "zh_CN" to "简体中文",
        "ja" to "日本語",
        "ko" to "한국어",
        "ar" to "العربية",
    )

    fun load(context: Context, code: String) {
        language = if (code in languages) code else "en"
        if (language == "en") {
            catalog = emptyMap()
            return
        }
        catalog = runCatching {
            val text = context.assets.open("locales/$language.json").bufferedReader().use { it.readText() }
            Core.json.parseToJsonElement(text).jsonObject.mapNotNull { (key, value) ->
                when (value) {
                    is JsonPrimitive -> value.contentOrNull?.takeIf { it.isNotEmpty() }?.let { key to listOf(it) }
                    is JsonArray -> value.mapNotNull { (it as? JsonPrimitive)?.contentOrNull }
                        .takeIf { it.isNotEmpty() }?.let { key to it }
                    is JsonObject -> null
                }
            }.toMap()
        }.getOrElse {
            Log.w("ZettelTr", "No usable catalog for $language", it)
            emptyMap()
        }
    }

    fun lookup(text: String): String = catalog[text]?.firstOrNull() ?: text

    fun lookupPlural(singular: String, plural: String, n: Int): String {
        val forms = catalog[singular] ?: return if (n == 1) singular else plural
        return forms[minOf(pluralIndex(language, n), forms.size - 1)]
    }

    /** CLDR plural rules for the supported languages (the same as zettelapp.i18n). */
    fun pluralIndex(language: String, count: Int): Int {
        val n = kotlin.math.abs(count)
        return when (language) {
            "zh_CN", "ja", "ko" -> 0
            "ru" -> when {
                n % 10 == 1 && n % 100 != 11 -> 0
                n % 10 in 2..4 && n % 100 !in 12..14 -> 1
                else -> 2
            }
            "ar" -> when {
                n in 0..2 -> n
                n % 100 in 3..10 -> 3
                n % 100 in 11..99 -> 4
                else -> 5
            }
            "fr", "pt_BR" -> if (n == 0 || n == 1) 0 else 1
            else -> if (n == 1) 0 else 1
        }
    }

    /** The code Python's i18n.resolve() understands for the device's language. */
    fun systemCode(): String {
        val locale = java.util.Locale.getDefault()
        return if (locale.country.isNotEmpty()) "${locale.language}_${locale.country}" else locale.language
    }
}

private val placeholder = Regex("""\{(\w+)\}""")

private fun fill(text: String, args: Array<out Pair<String, Any?>>): String {
    if (args.isEmpty()) return text
    val values = args.toMap()
    return placeholder.replace(text) { m -> values[m.groupValues[1]]?.toString() ?: m.value }
}

/** [text] in the interface language, with `{name}` placeholders filled from [args]. */
fun tr(text: String, vararg args: Pair<String, Any?>): String = fill(Tr.lookup(text), args)

/** The form of a counted text that fits [n]; `{n}` is filled with [n]. */
fun trn(singular: String, plural: String, n: Int, vararg args: Pair<String, Any?>): String =
    fill(Tr.lookupPlural(singular, plural, n), arrayOf("n" to n, *args))

/** A desktop menu entry's text in the interface language, without its accelerator ("&File", "ファイル(&F)"). */
fun trMenu(text: String): String =
    tr(text).replace(MENU_KEY_SUFFIX, "").replace(MENU_KEY, "$1")

private val MENU_KEY_SUFFIX = Regex("""\s*\(&\w\)""")
private val MENU_KEY = Regex("""&(.)""")
