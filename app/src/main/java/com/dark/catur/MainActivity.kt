package com.dark.catur
import android.app.Activity
import android.content.*
import android.database.sqlite.*
import android.net.Uri
import android.os.Bundle
import android.webkit.*
import androidx.webkit.WebViewAssetLoader
import org.json.*

class Db(c: Context) : SQLiteOpenHelper(c, "dark.db", null, 2) {
    override fun onCreate(d: SQLiteDatabase) { d.execSQL("CREATE TABLE book(k TEXT,m TEXT,w INTEGER,PRIMARY KEY(k,m))"); mk(d) }
    override fun onUpgrade(d: SQLiteDatabase, a: Int, b: Int) { mk(d) }
    private fun mk(d: SQLiteDatabase) { d.execSQL("CREATE TABLE IF NOT EXISTS saved(id INTEGER PRIMARY KEY AUTOINCREMENT,t INTEGER,j TEXT)") }
    fun gSave(j: String): Long { val d = writableDatabase; mk(d); d.execSQL("INSERT INTO saved(t,j) VALUES(?,?)", arrayOf(System.currentTimeMillis(), j)); return d.rawQuery("SELECT last_insert_rowid()", null).use { it.moveToFirst(); it.getLong(0) } }
    fun gList(): String { val a = JSONArray(); val d = writableDatabase; mk(d); d.rawQuery("SELECT id,t,j FROM saved ORDER BY id DESC", null).use { while (it.moveToNext()) a.put(JSONObject().put("id", it.getLong(0)).put("t", it.getLong(1)).put("j", it.getString(2))) }; return a.toString() }
    fun gDel(id: Long) { writableDatabase.execSQL("DELETE FROM saved WHERE id=?", arrayOf(id)) }
    fun add(k: String, m: String, w: Int) {
        val d = writableDatabase
        d.execSQL("INSERT OR IGNORE INTO book VALUES(?,?,0)", arrayOf(k, m))
        d.execSQL("UPDATE book SET w=w+? WHERE k=? AND m=?", arrayOf(w, k, m))
    }
    fun get(k: String): String {
        val a = JSONArray()
        readableDatabase.rawQuery("SELECT m,w FROM book WHERE k=? ORDER BY w DESC LIMIT 5", arrayOf(k)).use {
            while (it.moveToNext()) a.put(JSONObject().put("move", it.getString(0)).put("w", it.getInt(1)))
        }
        return a.toString()
    }
    fun count(): Int = readableDatabase.rawQuery("SELECT COUNT(*) FROM book", null).use { it.moveToFirst(); it.getInt(0) }
}

class Bridge(val d: Db, val w: WebView) {
    @JavascriptInterface fun aiReq(id: Int, url: String, key: String, body: String) {
        Thread {
            var code = 0; var out = ""
            try {
                val c = java.net.URL(url).openConnection() as java.net.HttpURLConnection
                c.requestMethod = "POST"; c.connectTimeout = 10000; c.readTimeout = 25000; c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json")
                c.setRequestProperty("Authorization", "Bearer " + key)
                c.outputStream.use { it.write(body.toByteArray()) }
                code = c.responseCode
                val st = if (code in 200..299) c.inputStream else c.errorStream
                out = st?.bufferedReader()?.use { it.readText() } ?: ""
            } catch (e: Exception) { code = -1; out = e.toString() }
            w.post { w.evaluateJavascript("window.aiCb(" + id + "," + JSONObject.quote(out) + "," + code + ")", null) }
        }.start()
    }
    @JavascriptInterface fun bookAdd(k: String, m: String, w: Int) { d.add(k, m, w) }
    @JavascriptInterface fun bookGet(k: String): String = d.get(k)
    @JavascriptInterface fun bookCount(): Int = d.count()
    @JavascriptInterface fun gameSave(j: String): Long = d.gSave(j)
    @JavascriptInterface fun gameList(): String = d.gList()
    @JavascriptInterface fun gameDel(id: Long) { d.gDel(id) }
}

class MainActivity : Activity() {
    var cb: ValueCallback<Array<Uri>>? = null
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        val loader = WebViewAssetLoader.Builder().addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this)).build()
        val w = WebView(this); setContentView(w)
        w.settings.javaScriptEnabled = true
        w.settings.mediaPlaybackRequiresUserGesture = false
        w.settings.domStorageEnabled = true
        w.addJavascriptInterface(Bridge(Db(this), w), "Android")
        w.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? {
                val x = loader.shouldInterceptRequest(r.url)
                if (x != null && (r.url.path ?: "").endsWith(".wasm")) x.mimeType = "application/wasm"
                return x
            }
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(v: WebView, c: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
                cb?.onReceiveValue(null); cb = c
                startActivityForResult(p.createIntent(), 1); return true
            }
        }
        w.loadUrl("https://appassets.androidplatform.net/assets/index.html")
    }
    override fun onActivityResult(r: Int, c: Int, d: Intent?) {
        cb?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(c, d)); cb = null
    }
}
