import unittest
from scripts.mobile_staging_bridge import authorized_transports, installed_mapping, Bridge

class MobileBridgeTests(unittest.TestCase):
    def test_only_authorized_device_and_no_unauthorized(self):
        lines="List of devices attached\nphone-ip:1234 device product:TECNO\nother:5555 device product:tv\nblocked unauthorized\n"
        identities={"phone-ip:1234":"owner-hash","other:5555":"other-hash"}
        self.assertEqual(authorized_transports(lines,lambda serial:identities[serial],"owner-hash"),["phone-ip:1234"])
    def test_mapping_parser_matches_exact_port(self):
        self.assertTrue(installed_mapping("UsbFfs tcp:8778 tcp:8778\n"))
        self.assertFalse(installed_mapping("UsbFfs tcp:8777 tcp:8777\nUsbFfs tcp:8778 tcp:8779\n"))
    def test_bridge_uses_only_exact_loopback_port_and_cleans_own_mapping(self):
        calls=[]
        def run(*args):
            calls.append(args)
            if args==("devices",):return "List of devices attached\nphone device\nother device\n"
            if args[-2:]==("getprop","ro.serialno"):return "owner" if args[1]=="phone" else "other"
            if args[-2:]==("reverse","--list"):
                return "UsbFfs tcp:8778 tcp:8778" if ("-s","phone","reverse","--no-rebind","tcp:8778","tcp:8778") in calls else ""
            return ""
        from hashlib import sha256
        bridge=Bridge(run,sha256(b"owner").hexdigest())
        bridge.tick();bridge.cleanup()
        self.assertIn(("-s","phone","reverse","--no-rebind","tcp:8778","tcp:8778"),calls)
        self.assertIn(("-s","phone","reverse","--remove","tcp:8778"),calls)
        self.assertNotIn(("-s","other","reverse","--no-rebind","tcp:8778","tcp:8778"),calls)
    def test_existing_mapping_not_removed(self):
        calls=[]
        def run(*args):
            calls.append(args)
            if args==("devices",):return "List of devices attached\nphone device\n"
            if args[-2:]==("getprop","ro.serialno"):return "owner"
            if args[-2:]==("reverse","--list"):return "UsbFfs tcp:8778 tcp:8778"
            return ""
        from hashlib import sha256
        bridge=Bridge(run,sha256(b"owner").hexdigest())
        bridge.tick();bridge.cleanup()
        self.assertNotIn(("-s","phone","reverse","--remove","tcp:8778"),calls)
