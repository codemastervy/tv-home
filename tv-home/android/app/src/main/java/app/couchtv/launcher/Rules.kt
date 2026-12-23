package app.couchtv.launcher

import android.content.Intent
import java.io.ByteArrayOutputStream
import java.io.InputStream

/**
 * Who may change the home's settings. The home screen itself has to be open to every app (that is what
 * a home screen is), so its own address must never accept settings. They only count when they came
 * through the ".Setup" alias in the manifest, which Android opens only for ADB (it asks for the DUMP
 * permission, which the shell has and an installed app cannot get).
 */
object SetupIntent {
    const val ALIAS = "app.couchtv.launcher.Setup"

    fun trusted(i: Intent): Boolean = trusted(i.component?.className)
    fun trusted(className: String?): Boolean = className == ALIAS
}

/** A question typed on the TV, made safe to hand to the assistant: one line, at most 200 characters. */
object AssistQuery {
    private val CONTROL = Regex("[\\u0000-\\u001f\\u007f]+")
    fun clean(q: String?): String = q?.replace(CONTROL, " ")?.trim()?.take(200) ?: ""
}

/** Reads a stream, giving up past [max] bytes: another app or a web server chose what is in it. */
object Bounded {
    fun read(inp: InputStream, max: Int): ByteArray? {
        val out = ByteArrayOutputStream()
        val buf = ByteArray(16 * 1024)
        while (true) {
            val n = inp.read(buf)
            if (n < 0) return out.toByteArray()
            if (out.size() + n > max) return null
            out.write(buf, 0, n)
        }
    }
}
