package app.couchtv.launcher

/** Small decisions with no Android in them, so RulesTest can check them on a computer. */
object Rules {
    private val IPV4 = Regex("(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})")
    private val HOME_NAMES = listOf(".local", ".lan", ".home", ".internal", ".home.arpa", ".localdomain")

    /**
     * Is this host at home? Plain http (no encryption) may only carry the Home Assistant token to one
     * of these: a private or Tailscale address, a name only a home network knows, or this device.
     */
    fun isHomeHost(host: String): Boolean {
        val h = host.trim().trim('[', ']').trimEnd('.').lowercase()
        if (h.isEmpty()) return false
        IPV4.matchEntire(h)?.let { m ->
            val p = m.groupValues.drop(1).map { it.toInt() }
            if (p.any { it > 255 }) return false
            return p[0] == 10 || p[0] == 127 || (p[0] == 192 && p[1] == 168) || (p[0] == 172 && p[1] in 16..31) ||
                (p[0] == 169 && p[1] == 254) || (p[0] == 100 && p[1] in 64..127)
        }
        if (h.contains(':')) return h == "::1" || Regex("(f[cd][0-9a-f]{2}|fe[89ab][0-9a-f]):.*").matches(h)
        if (h.all { it.isDigit() } || h.startsWith("0x")) return false   // a number is an address in disguise
        return !h.contains('.') || HOME_NAMES.any { h.endsWith(it) }
    }

    /**
     * May this caller change the home's settings? They come over ADB (tv-home/tools), whose activity
     * starts are made by the shell. Any other app on the TV can start the home too, but not configure it.
     * [claimed]: the intent brought its own idea of who sent it, which Android would report instead.
     */
    fun maySendSettings(referrer: String?, claimed: Boolean, self: String): Boolean =
        !claimed && referrer in setOf("android-app://com.android.shell", "android-app://$self")

    /** Has the page died [limit] times within [windowMs]? [times] are when it did, newest last. */
    fun tooMany(times: List<Long>, now: Long, limit: Int = 3, windowMs: Long = 60_000L): Boolean =
        times.count { now - it in 0..windowMs } >= limit

    /** True when version a is newer than b ("v0.4" > "0.3", "0.10" > "0.9"). */
    fun newer(a: String, b: String): Boolean {
        val x = parts(a)
        val y = parts(b)
        for (i in 0 until maxOf(x.size, y.size)) {
            val p = x.getOrElse(i) { 0 }
            val q = y.getOrElse(i) { 0 }
            if (p != q) return p > q
        }
        return false
    }

    private fun parts(v: String) = v.trim().removePrefix("v").split('.', '-', '+')
        .map { s -> s.takeWhile { it.isDigit() }.toIntOrNull() ?: 0 }

    /** Published titles kept from one app and in all, so an app that publishes hundreds cannot crowd out the rest. */
    const val PUBLISHED_PER_APP = 40
    const val PUBLISHED_MAX = 400
}
