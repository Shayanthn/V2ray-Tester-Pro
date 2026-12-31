import logging
import unittest

from utils.security_validator import SecurityValidator


class ConfigValidationTests(unittest.TestCase):
    def setUp(self):
        self.validator = SecurityValidator(
            max_uri_length=4096,
            protocol_whitelist={"vmess", "vless"},
            banned_payloads={"shutdown"},
            ip_blacklist={"203.0.113.8"},
            domain_blacklist={"blocked.example"},
            logger=logging.getLogger("test-config-validation"),
        )

    def test_accepts_minimal_valid_config(self):
        config = {
            "inbounds": [{"protocol": "http", "port": 1080}],
            "outbounds": [{"protocol": "vless", "settings": {"vnext": []}}],
        }

        self.assertEqual(self.validator.get_config_issues(config), [])
        self.assertTrue(self.validator.validate_config(config))

    def test_reports_malformed_sections_and_entries(self):
        config = {
            "inbounds": {},
            "outbounds": [{"settings": []}],
        }

        issues = self.validator.get_config_issues(config)

        self.assertTrue(any("outbound must be an object" in issue for issue in issues))
        self.assertIn("'inbounds' must be an array when provided.", issues)
        self.assertTrue(any("protocol" in issue for issue in issues))
        self.assertTrue(any("settings must be an object" in issue for issue in issues))

    def test_rejects_blocked_server_address(self):
        config = {
            "outbounds": [
                {
                    "protocol": "vless",
                    "settings": {"vnext": [{"address": "203.0.113.8"}]},
                }
            ]
        }

        self.assertIn(
            "Blocked server address: 203.0.113.8",
            self.validator.get_config_issues(config),
        )
        self.assertFalse(self.validator.validate_config(config))

    def test_rejects_non_object_root_and_blocked_payload(self):
        self.assertTrue(self.validator.get_config_issues([]))
        self.assertTrue(
            self.validator.get_config_issues(
                {"outbounds": [{"protocol": "vless", "remark": "shutdown now"}]}
            )
        )


if __name__ == "__main__":
    unittest.main()
