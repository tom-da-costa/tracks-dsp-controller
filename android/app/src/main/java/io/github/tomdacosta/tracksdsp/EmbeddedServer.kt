package io.github.tomdacosta.tracksdsp

import android.content.Context
import android.os.SystemClock
import android.util.Log
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.security.SecureRandom
import java.util.concurrent.Executors

/**
 * Direct mode (prototype): the Python server (tracks_dsp_controller/embedded.py) inside this
 * process, on the loopback interface. Any app of the phone can reach that port, so the access
 * code is a random one, made up at each start and given to the UI only.
 */
object EmbeddedServer {
    private const val TAG = "TdspServer"
    private const val MODULE = "tracks_dsp_controller.embedded"

    private val executor = Executors.newSingleThreadExecutor()

    @Volatile
    private var state = JSONObject().put("state", "stopped")

    val json: String get() = state.toString()
    val active: Boolean get() = state.getString("state") in setOf("starting", "running")

    @Synchronized
    fun start(context: Context) {
        if (active) return
        state = JSONObject().put("state", "starting")
        val app = context.applicationContext
        executor.execute {
            state = try {
                val begin = SystemClock.elapsedRealtime()
                if (!Python.isStarted()) Python.start(AndroidPlatform(app))
                val python = SystemClock.elapsedRealtime()
                val pin = ByteArray(16).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it) }
                val port = Python.getInstance().getModule(MODULE)
                    .callAttr("start", pin, BuildConfig.VERSION_NAME).toInt()
                val end = SystemClock.elapsedRealtime()
                Log.i(TAG, "started on port $port: python ${python - begin} ms, server ${end - python} ms")
                JSONObject().put("state", "running").put("origin", "http://127.0.0.1:$port").put("pin", pin)
            } catch (e: Throwable) { // a native library that does not load is an Error
                Log.e(TAG, "the server did not start", e)
                JSONObject().put("state", "failed").put("error", e.message ?: e.toString())
            }
        }
    }

    @Synchronized
    fun stop() {
        if (!active) return
        state = JSONObject().put("state", "stopped")
        executor.execute {
            val stopped = runCatching { Python.getInstance().getModule(MODULE).callAttr("stop").toBoolean() }
            Log.i(TAG, "stopped: $stopped")
        }
    }
}
