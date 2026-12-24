package app.couchtv.launcher

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream

class RulesTest {
    @Test fun settingsOnlyComeThroughTheSetupAlias() {
        assertTrue(SetupIntent.trusted("app.couchtv.launcher.Setup"))
        assertFalse(SetupIntent.trusted("app.couchtv.launcher.MainActivity"))
        assertFalse(SetupIntent.trusted(null as String?))
    }

    @Test fun questionsAreOneShortLine() {
        assertEquals("what is on", AssistQuery.clean("  what\nis\u0000on "))
        assertEquals("", AssistQuery.clean(null))
        assertEquals("", AssistQuery.clean(" \t "))
        assertEquals(200, AssistQuery.clean("x".repeat(500)).length)
    }

    @Test fun readingStopsAtTheLimit() {
        val b = ByteArray(40_000) { it.toByte() }
        assertArrayEquals(b, Bounded.read(ByteArrayInputStream(b), 40_000))
        assertNull(Bounded.read(ByteArrayInputStream(b), 39_999))
        assertEquals(0, Bounded.read(ByteArrayInputStream(ByteArray(0)), 10)!!.size)
    }
}
