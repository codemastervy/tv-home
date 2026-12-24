"""send-config.py: what goes to the TV, and what is refused. No TV and no adb needed."""
import base64, importlib.util, json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "tv-home", "tools", "send-config.py")
spec = importlib.util.spec_from_file_location("send_config", PATH)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
TOKEN = "test-token-" + "x" * 20
HA = {"url": "http://homeassistant.local:8123", "climate": [{"entity": "climate.lounge", "name": "Lounge"}],
      "scenes": [{"entity": "script.good_night"}], "doorbell": {"entity": "event.front_door", "camera": "camera.front_door"}}


class SendConfig(unittest.TestCase):
    def sent(self, lines, extra):
        return json.loads(base64.b64decode(lines[-1].split(f"--es {extra} ")[1].split()[0]))

    def test_what_is_sent(self):
        cfg = {"home": {"picks": [{"title": "O'Brien \"; reboot; $(id) é", "app": "a.b"}]}, "home_assistant": HA, "secret": 1}
        lines, _ = S.commands(cfg, TOKEN)
        self.assertRegex("\n".join(lines), r"\A[A-Za-z0-9 ._/=+\n-]+\Z")   # nothing the TV's shell could act on
        page = self.sent(lines, "config_b64")
        self.assertEqual(page["home"], cfg["home"])
        self.assertEqual(sorted(page), ["demo", "home", "tmdb", "weather"])
        self.assertNotIn(TOKEN, json.dumps(page))
        ha = self.sent(lines, "ha_b64")
        self.assertEqual((ha["url"], ha["token"], ha["climate"][0]["entity"]), (HA["url"], TOKEN, "climate.lounge"))
        self.assertIn("SYSTEM_ALERT_WINDOW allow", lines[0])

    def test_smart_home_off(self):
        for cfg in ({}, {"home_assistant": {**HA, "enabled": False}}):
            lines, ha = S.commands(cfg, TOKEN)
            self.assertIsNone(ha)
            self.assertTrue(lines[-1].endswith("--es ha_b64 none"))
            self.assertIn("SYSTEM_ALERT_WINDOW default", lines[0])

    def test_refused(self):
        for change in ({"url": "http://example.com:8123"}, {"url": "ftp://homeassistant.local"}, {"url": "http://user:pw@homeassistant.local"},
                       {"url": "http://[bad"}, {"climate": [{"entity": "lock.front_door"}]}, {"scenes": [{"entity": "scene.a; reboot"}]},
                       {"doorbell": {"entity": "light.x"}}, {"doorbell": {"entity": "event.x", "camera": "lock.x"}}):
            with self.assertRaises(S.Bad, msg=str(change)):
                S.smart_home({"home_assistant": {**HA, **change}}, TOKEN)
        with self.assertRaises(S.Bad):
            S.smart_home({"home_assistant": HA}, "")
        self.assertEqual(S.smart_home({"home_assistant": {**HA, "url": "https://ha.example.com"}}, TOKEN)["url"], "https://ha.example.com")

    def test_home_addresses(self):
        for h in ("192.168.1.2", "10.1.1.1", "172.20.0.1", "100.100.1.1", "homeassistant", "ha.local", "fd00::1"):
            self.assertTrue(S.at_home(h), h)
        for h in ("", "8.8.8.8", "172.32.0.1", "example.com", "3232235777", "0xc0a80101", "2001:db8::1"):
            self.assertFalse(S.at_home(h), h)

    def test_command_line(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "config.json")
        json.dump({"home_assistant": HA}, open(path, "w"))
        env = {**os.environ, "HOME_ASSISTANT_TOKEN": TOKEN}
        env.pop("I_MEAN_A_REAL_TV", None)
        run = lambda *a: subprocess.run([sys.executable, PATH, *a, "--config", path], env=env, capture_output=True, text=True, timeout=30)
        dry = run("emulator-5554", "--dry-run")
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertNotIn(TOKEN, dry.stdout + dry.stderr)
        real = run("192.168.1.50:5555")
        self.assertEqual(real.returncode, 1)
        self.assertIn("Not an emulator", real.stdout)
        open(path, "w").write("{ not json")
        self.assertEqual(run("emulator-5554", "--dry-run").returncode, 1)


if __name__ == "__main__":
    unittest.main()
