import base64
import tempfile
import unittest
from pathlib import Path

from core.config_importer import ConfigImporter


URI_ONE = "vless://11111111-1111-4111-8111-111111111111@one.example:443?security=tls"
URI_TWO = "trojan://password@two.example:443?security=tls"


class ConfigImporterTests(unittest.TestCase):
    def setUp(self):
        self.importer = ConfigImporter(max_bytes=4096)

    def test_extracts_unique_uris_and_counts_duplicates(self):
        report = self.importer.parse_text(f"\ufeff# subscription\n{URI_ONE}\n{URI_ONE}\n{URI_TWO}\n")

        self.assertEqual(report.uris, (URI_ONE, URI_TWO))
        self.assertEqual(report.duplicates, 1)
        self.assertEqual(report.skipped_lines, 0)
        self.assertFalse(report.decoded_base64)

    def test_decodes_wrapped_url_safe_base64(self):
        encoded = base64.urlsafe_b64encode(f"{URI_ONE}\n{URI_TWO}".encode()).decode().rstrip("=")
        wrapped = f"{encoded[:32]}\n{encoded[32:]}"

        report = self.importer.parse_text(wrapped)

        self.assertEqual(report.uris, (URI_ONE, URI_TWO))
        self.assertTrue(report.decoded_base64)

    def test_reads_json_subscription_shape(self):
        report = self.importer.parse_text(
            '{"configs": ["' + URI_ONE + '", "' + URI_TWO + '"]}'
        )

        self.assertEqual(report.uris, (URI_ONE, URI_TWO))

    def test_file_import_enforces_utf8_and_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "subscription.txt"
            path.write_text(URI_ONE, encoding="utf-8")
            self.assertEqual(self.importer.parse_file(path).uris, (URI_ONE,))

            path.write_bytes(b"x" * 4097)
            with self.assertRaisesRegex(ValueError, "exceeds"):
                self.importer.parse_file(path)

            path.write_bytes(b"\xff")
            with self.assertRaisesRegex(ValueError, "UTF-8"):
                self.importer.parse_file(path)

    def test_rejects_non_text_and_over_limit_inputs(self):
        with self.assertRaises(TypeError):
            self.importer.parse_text(None)
        with self.assertRaisesRegex(ValueError, "exceeds"):
            self.importer.parse_text("x" * 4097)


if __name__ == "__main__":
    unittest.main()
