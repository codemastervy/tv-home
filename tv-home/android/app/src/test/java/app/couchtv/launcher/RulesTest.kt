package app.couchtv.launcher

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RulesTest {
    @Test fun homeHosts() {
        for (h in listOf("192.168.1.20", "10.0.0.5", "172.16.0.1", "172.31.255.1", "127.0.0.1", "169.254.3.4", "100.64.1.1",
            "homeassistant.local", "HomeAssistant.Local.", "homeassistant", "ha.lan", "ha.home.arpa", "::1", "[fd12:3456::1]", "fe80::1"))
            assertTrue(h, Rules.isHomeHost(h))
    }

    @Test fun hostsThatAreNotAtHome() {
        for (h in listOf("", "example.com", "8.8.8.8", "172.32.0.1", "172.15.0.1", "192.169.1.1", "100.128.0.1", "192.168.1.999",
            "192.168.1.20.example.com", "local.example.com", "3232235777", "0xC0A80101", "2001:db8::1", "fd.example.com"))
            assertFalse(h, Rules.isHomeHost(h))
    }

    @Test fun onlyAComputerSendsSettings() {
        val me = "app.couchtv.launcher"
        assertTrue(Rules.maySendSettings("android-app://com.android.shell", false, me))
        assertTrue(Rules.maySendSettings("android-app://$me", false, me))
        assertFalse(Rules.maySendSettings("android-app://com.example.game", false, me))
        assertFalse("a sender that names itself is not believed", Rules.maySendSettings("android-app://com.android.shell", true, me))
        assertFalse(Rules.maySendSettings(null, false, me))
        assertFalse(Rules.maySendSettings("https://com.android.shell", false, me))
    }

    @Test fun aPageThatKeepsDying() {
        assertFalse(Rules.tooMany(listOf(1_000, 2_000), 2_000))
        assertTrue(Rules.tooMany(listOf(1_000, 2_000, 3_000), 3_000))
        assertFalse("spread out over the evening is not a loop", Rules.tooMany(listOf(0, 100_000, 200_000), 200_000))
    }

    @Test fun updateVersions() {
        assertTrue(Rules.newer("v0.13", "0.12"))
        assertTrue(Rules.newer("0.10", "0.9"))
        assertFalse(Rules.newer("0.12", "0.12.0"))
        assertFalse(Rules.newer("0.11.9", "0.12"))
    }
}
