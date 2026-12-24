package com.dutrairs.zettelapp.ui.notes

import android.annotation.SuppressLint
import android.graphics.Color as AndroidColor
import android.view.ViewGroup
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.Color
import com.dutrairs.zettelapp.ui.theme.LocalZettelColors
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewAssetLoader
import androidx.webkit.WebViewFeature
import com.dutrairs.zettelapp.core.Tr
import com.dutrairs.zettelapp.ui.components.Loading
import java.io.File
import java.io.FileInputStream

private const val ORIGIN = "https://appassets.androidplatform.net/"
private val ASSET_NAME = Regex("""^[A-Za-z0-9][A-Za-z0-9._-]{0,200}$""")

/** What the reading view shows above the note's own text. */
data class ReadingHeader(
    val title: String,
    val tags: List<String>,
    val meta: String,
    val url: String,
    val picture: String,
)

/**
 * A note rendered by the core (zettelapp.core.render), shown in a WebView styled like the app.
 *
 * Nothing in a note can run or reach out: JavaScript is off, file and content access are off,
 * every request other than a picture from the vault's assets folder gets an empty answer, and
 * links come back to [onLink] instead of being followed.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun ReadingView(
    header: ReadingHeader?,
    html: String,
    assetsDir: String,
    textSize: Int,
    bottomPadding: Dp,
    onLink: (String) -> Unit,
    modifier: Modifier = Modifier,
    justify: Boolean = false,
    lineSpacing: Int = 160, // percent of the text size
    paragraphSpacing: Int = 80, // the space under a paragraph, percent of the text size
    font: String = "", // a key of NOTE_FONTS
    embedded: Boolean = false, // as tall as what it shows and with no margins, inside something that scrolls
) {
    val colors = MaterialTheme.colorScheme
    val onLinkState = rememberUpdatedState(onLink)
    val zettel = LocalZettelColors.current
    val page = remember(header, html, colors, zettel, textSize, bottomPadding, justify, lineSpacing, paragraphSpacing, font, embedded) {
        val spacing = PageStyle(lineSpacing, paragraphSpacing, zettel.link, zettel.highlight, font.ifEmpty { "sans-serif" })
        val frame = if (embedded) EMBEDDED else "body { padding: 4px 20px ${bottomPadding.value.toInt() + 24}px; }"
        page(header, html, colors, textSize, frame, justify, spacing)
    }
    // A WebView's first page can take a moment (Chromium starting): fade it in once drawn.
    var ready by remember { mutableStateOf(false) }
    val alpha by animateFloatAsState(if (ready) 1f else 0f, tween(180), label = "page")
    Box(modifier) {
    if (!ready && !embedded) Loading()
    AndroidView(
        modifier = (if (embedded) Modifier.fillMaxWidth() else Modifier.fillMaxSize()).graphicsLayer { this.alpha = alpha },
        factory = { context ->
            val loader = WebViewAssetLoader.Builder()
                .addPathHandler("/vault-assets/") { path -> vaultAsset(assetsDir, path) }
                .addPathHandler("/fonts/") { path -> mathFont(context, path) }
                .build()
            WebView(context).apply {
                if (embedded) layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
                setBackgroundColor(AndroidColor.TRANSPARENT)
                isVerticalScrollBarEnabled = !embedded
                settings.javaScriptEnabled = false
                settings.allowFileAccess = false
                settings.allowContentAccess = false
                settings.domStorageEnabled = false
                settings.setSupportZoom(false)
                if (WebViewFeature.isFeatureSupported(WebViewFeature.ALGORITHMIC_DARKENING)) {
                    WebSettingsCompat.setAlgorithmicDarkeningAllowed(settings, false) // we style it
                }
                webViewClient = object : WebViewClient() {
                    override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
                        // The page itself, from loadDataWithBaseURL; anything else must be a vault picture
                        // or the math font.
                        if (request.isForMainFrame && request.url.scheme == "data") return null
                        return loader.shouldInterceptRequest(request.url)
                            ?: WebResourceResponse("text/plain", "utf-8", 403, "Blocked", emptyMap(), null)
                    }

                    override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                        onLinkState.value(request.url.toString())
                        return true
                    }

                    override fun onPageCommitVisible(view: WebView, url: String?) {
                        ready = true
                    }

                    override fun onPageFinished(view: WebView, url: String?) {
                        ready = true
                        val y = (view.tag as? Shown)?.restoreY ?: return
                        view.post { view.scrollTo(0, y) }
                    }
                }
                tag = Shown()
            }
        },
        update = { view ->
            val shown = view.tag as Shown
            if (shown.page != page) {
                // The same note shown again (a box ticked, a setting changed) keeps its place.
                shown.restoreY = if (shown.title == header?.title) view.scrollY else null
                shown.page = page
                shown.title = header?.title
                view.loadDataWithBaseURL(ORIGIN, page, "text/html", "utf-8", null)
            }
        },
    )
    }
}

/**
 * Start Chromium before the first note is opened, so its page shows at once: the first
 * WebView of a process takes a second or more to create on a slow phone.
 */
fun warmUpWebView(context: android.content.Context) {
    runCatching { WebView(context).destroy() }
}

/** What a reading view is showing, kept on the WebView itself. */
private class Shown(var page: String? = null, var title: String? = null, var restoreY: Int? = null)

/**
 * Noto Sans Math (SIL OFL 1.1, assets/fonts/NotoSansMath-OFL.txt), the one file served from the
 * APK's assets: the device's fonts have no OpenType MATH table, without which the WebView can't
 * stretch brackets, roots and big operators to fit what they hold.
 */
private fun mathFont(context: android.content.Context, path: String): WebResourceResponse? {
    if (path != MATH_FONT) return null
    return WebResourceResponse("font/otf", null, context.assets.open("fonts/$MATH_FONT"))
}

private const val EMBEDDED = "body { padding: 0; } body > :first-child { margin-top: 0; } body > :last-child { margin-bottom: 0; }"
private const val MATH_FONT = "NotoSansMath-Regular.otf"

private fun vaultAsset(assetsDir: String, path: String): WebResourceResponse? {
    val name = android.net.Uri.decode(path)
    if (!ASSET_NAME.matches(name)) return null
    val file = File(assetsDir, name)
    if (!file.isFile) return null
    val mime = when (file.extension.lowercase()) {
        "png" -> "image/png"
        "jpg", "jpeg" -> "image/jpeg"
        "gif" -> "image/gif"
        "webp" -> "image/webp"
        "svg" -> "image/svg+xml"
        "bmp" -> "image/bmp"
        else -> return null
    }
    return WebResourceResponse(mime, null, FileInputStream(file))
}

private fun Color.css(): String {
    val argb = toArgb()
    val a = (argb ushr 24 and 0xFF) / 255f
    return "rgba(${argb shr 16 and 0xFF},${argb shr 8 and 0xFF},${argb and 0xFF},$a)"
}

private fun esc(text: String): String =
    text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;")

/**
 * The reading view's line height and the space under a paragraph (percent of the text size),
 * and the colours of links and of selected text.
 */
private data class PageStyle(val line: Int, val paragraph: Int, val link: Color, val highlight: Color, val font: String)

private fun page(
    header: ReadingHeader?,
    body: String,
    c: ColorScheme,
    textSize: Int,
    frame: String, // the page's margins, as CSS
    justify: Boolean,
    spacing: PageStyle,
): String {
    val head = buildString {
        if (header != null) {
            if (header.picture.isNotEmpty()) append("<img class=\"cover\" src=\"${esc(header.picture)}\" alt=\"\">")
            append("<h1 class=\"title\">${esc(header.title)}</h1>")
            append("<div class=\"meta\">")
            header.tags.forEach { append("<a class=\"tag\" href=\"zettel-tag:${esc(android.net.Uri.encode(it))}\">#${esc(it)}</a>") }
            if (header.meta.isNotEmpty()) append("<span class=\"when\">${esc(header.meta)}</span>")
            append("</div>")
            if (header.url.isNotEmpty()) {
                append("<a class=\"source\" href=\"${esc(header.url)}\">${esc(header.url)}</a>")
            }
        }
    }
    val dir = if (Tr.rightToLeft) "rtl" else "ltr"
    return """<!DOCTYPE html><html dir="$dir"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
@font-face { font-family: "Noto Sans Math"; src: url("/fonts/$MATH_FONT"); }
:root { color-scheme: light dark; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0 auto; max-width: 36em; font-family: ${spacing.font};
  font-size: ${textSize}px; line-height: ${spacing.line / 100.0}; color: ${c.onSurface.css()}; background: transparent;
  overflow-wrap: anywhere; ${if (justify) "text-align: justify; hyphens: auto;" else ""} }
.cover { width: 100%; max-height: 240px; object-fit: cover; border-radius: 20px; margin: 8px 0 4px; }
h1.title { font-size: 1.6em; font-weight: 500; line-height: 1.25; margin: 12px 0 8px; }
.meta { display: flex; flex-wrap: wrap; gap: 6px 8px; align-items: center; margin-bottom: 14px; }
a.tag { font-size: 0.8em; padding: 3px 10px; border-radius: 8px; text-decoration: none;
  background: ${c.secondaryContainer.css()}; color: ${c.onSecondaryContainer.css()}; }
.when { font-size: 0.8em; color: ${c.onSurfaceVariant.css()}; }
a.source { display: block; font-size: 0.85em; margin: -6px 0 14px; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }
a { color: ${spacing.link.css()}; text-decoration: none; }
a[href^="zettel:"] { border-bottom: 1px solid ${spacing.link.copy(alpha = 0.35f).css()}; }
::selection { background: ${spacing.highlight.copy(alpha = 0.4f).css()}; }
a[href^="zettel-new:"] { color: ${c.tertiary.css()}; border-bottom: 1px dashed ${c.tertiary.css()}; }
a[href^="zettel-task:"] { color: ${spacing.link.css()}; font-size: 1.25em; line-height: 1; border: 0; padding: 0 2px; }
h1, h2, h3, h4 { line-height: 1.3; font-weight: 500; margin: 1.3em 0 0.4em; }
h1 { font-size: 1.45em; } h2 { font-size: 1.25em; } h3 { font-size: 1.1em; }
p, ul, ol, blockquote, pre, table { margin: 0 0 ${spacing.paragraph / 100.0}em; }
$frame
ul, ol { padding-inline-start: 1.4em; }
li { margin: 0.2em 0; }
blockquote { border-inline-start: 4px solid ${c.primary.copy(alpha = 0.5f).css()}; margin-inline: 0;
  padding: 2px 14px; color: ${c.onSurfaceVariant.css()}; background: ${c.surfaceContainerLow.css()};
  border-radius: 0 12px 12px 0; }
code { font-family: monospace; font-size: 0.9em; background: ${c.surfaceContainerHigh.css()};
  padding: 1px 5px; border-radius: 6px; }
pre { background: ${c.surfaceContainerHigh.css()}; padding: 12px 14px; border-radius: 12px; overflow-x: auto; }
pre code { background: none; padding: 0; }
img { max-width: 100%; height: auto; border-radius: 12px; }
p.picture { text-align: center; }
hr { border: 0; border-top: 1px solid ${c.outlineVariant.css()}; margin: 1.5em 0; }
table { border-collapse: collapse; display: block; overflow-x: auto; }
th, td { border: 1px solid ${c.outlineVariant.css()}; padding: 6px 10px; text-align: start; }
th { background: ${c.surfaceContainer.css()}; font-weight: 500; }
math { font-family: "Noto Sans Math", math; font-size: 1.05em; }
math[display="block"] { margin: 0.4em 0; overflow-x: auto; overflow-y: hidden; padding: 2px 0; }
math[display="block"] + br { display: none; } /* the formula is a line of its own already */
.missing-image { color: ${c.onSurfaceVariant.css()}; font-style: italic; }
ul.mindmap { list-style: none; padding-inline-start: 0; margin-top: 1.5em; }
ul.mindmap ul { list-style: none; padding-inline-start: 1.2em; border-inline-start: 2px solid ${c.outlineVariant.css()}; }
ul.mindmap li { margin: 0.35em 0; }
</style></head><body>$head$body</body></html>"""
}
