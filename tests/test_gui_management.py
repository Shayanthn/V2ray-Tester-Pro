import asyncio
import logging
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from core.app_state import AppState
from gui.main_window import MainWindow
from gui.worker import Worker


class GuiManagementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config = SimpleNamespace(
            APP_NAME="V2Ray Tester",
            APP_VERSION="5.3.0",
            ICON_PATH="",
            DATA_DIR=self.temp_dir.name,
            MAX_URI_LENGTH=4096,
            PROTOCOL_WHITELIST={"vmess", "vless", "trojan", "shadowsocks", "ss"},
            BANNED_PAYLOADS={"shutdown"},
            IP_BLACKLIST=set(),
            DOMAIN_BLACKLIST=set(),
        )
        self.state = AppState(adaptive_batch_min=1, adaptive_sleep_max=0)
        self.window = MainWindow(
            app_state=self.state,
            worker_factory=lambda: None,
            config=self.config,
            logger=logging.getLogger("test-gui-management"),
        )

    def tearDown(self):
        self.window.close()
        self.temp_dir.cleanup()

    def test_import_pasted_configs_deduplicates_and_stages(self):
        uri = "vless://11111111-1111-4111-8111-111111111111@one.example:443?security=tls"
        self.window.import_editor.setPlainText(f"{uri}\n{uri}")

        self.window.import_pasted_configs()

        self.assertEqual(self.window.pending_uris, [uri])
        self.assertEqual(self.window.pending_list.count(), 1)
        self.assertEqual(self.window.import_count_label.text(), "1 queued")

    def test_results_filter_sort_and_multi_select_data(self):
        result = {
            "protocol": "vless",
            "address": "one.example",
            "ping": 12,
            "jitter": 2,
            "download_speed": 5.2,
            "upload_speed": 1.1,
            "country": "Example",
            "uri": "vless://node",
        }
        self.state.results.append(result)
        self.state.found = 1
        self.state.stats["avg_ping"] = 12
        self.state.stats["avg_download"] = 5.2

        self.window.add_result(result)
        self.window.results_search.setText("one.example")

        self.assertEqual(self.window.table.columnCount(), 8)
        self.assertFalse(self.window.table.isRowHidden(0))
        self.window.results_search.setText("not-found")
        self.assertTrue(self.window.table.isRowHidden(0))

        self.window.results_search.clear()
        self.window.table.selectRow(0)
        self.assertEqual(self.window.get_selected_results(), [result])
        self.assertEqual(self.window.get_selected_uri(), result["uri"])

    def test_numeric_columns_sort_as_numbers(self):
        slow = {"protocol": "vless", "address": "slow", "ping": 12}
        fast = {"protocol": "vless", "address": "fast", "ping": 2}
        self.state.results.extend([slow, fast])
        self.window.add_result(slow)
        self.window.add_result(fast)

        self.window.table.setSortingEnabled(True)
        self.window.table.sortItems(2, Qt.SortOrder.AscendingOrder)

        self.assertEqual(self.window.table.item(0, 1).text(), "fast")

    def test_worker_deduplicates_and_validates_imported_uris(self):
        accepted = "vless://11111111-1111-4111-8111-111111111111@one.example:443"
        validator = SimpleNamespace(
            validate_uri=lambda uri: uri.startswith("vless://")
        )
        worker = Worker(
            app_state=self.state,
            test_runner=SimpleNamespace(security_validator=validator),
            config_processor=None,
            network_manager=None,
            config_discoverer=None,
            subscription_manager=None,
            aggregator_links=[],
            direct_config_sources=[],
            max_concurrent_tests=1,
            adaptive_testing=False,
            adaptive_batch_max=1,
            adaptive_batch_min=1,
            adaptive_sleep_min=0,
            adaptive_sleep_max=0,
            logger=logging.getLogger("test-worker-queue"),
            manual_uris=[accepted, accepted],
        )

        queued = asyncio.run(worker._queue_uris([accepted, "invalid://node"]))

        self.assertEqual(queued, 1)
        self.assertEqual(worker.config_queue.qsize(), 1)
        self.assertEqual(worker.unique_uris, {accepted})

    def test_stopped_worker_marks_queued_items_done(self):
        self.state.stop_signal.set()
        worker = Worker(
            app_state=self.state,
            test_runner=None,
            config_processor=None,
            network_manager=None,
            config_discoverer=None,
            subscription_manager=None,
            aggregator_links=[],
            direct_config_sources=[],
            max_concurrent_tests=1,
            adaptive_testing=False,
            adaptive_batch_max=1,
            adaptive_batch_min=1,
            adaptive_sleep_min=0,
            adaptive_sleep_max=0,
            logger=logging.getLogger("test-worker-stop"),
        )

        async def run_stopped_worker():
            worker.semaphore = asyncio.Semaphore(1)
            await worker.config_queue.put("vless://pending")
            task = asyncio.create_task(worker._worker(0))
            await asyncio.wait_for(worker.config_queue.join(), timeout=1)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        asyncio.run(run_stopped_worker())

    def test_worker_error_does_not_double_complete_queue_item(self):
        def fail_build(_uri, _port):
            raise ValueError("bad config")

        worker = Worker(
            app_state=self.state,
            test_runner=None,
            config_processor=SimpleNamespace(
                build_config_from_uri=fail_build
            ),
            network_manager=None,
            config_discoverer=None,
            subscription_manager=None,
            aggregator_links=[],
            direct_config_sources=[],
            max_concurrent_tests=1,
            adaptive_testing=False,
            adaptive_batch_max=1,
            adaptive_batch_min=1,
            adaptive_sleep_min=0,
            adaptive_sleep_max=0,
            logger=logging.getLogger("test-worker-error"),
        )

        async def run_failing_worker():
            worker.semaphore = asyncio.Semaphore(1)
            worker.session = None
            await worker.config_queue.put("vless://invalid")
            task = asyncio.create_task(worker._worker(0))
            await asyncio.wait_for(worker.config_queue.join(), timeout=1)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        asyncio.run(run_failing_worker())
        self.assertEqual(self.state.progress, 1)
        self.assertEqual(self.state.failed, 1)


if __name__ == "__main__":
    unittest.main()
