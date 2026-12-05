import logging
import qrcode
import io
import json
import os
import tempfile
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QPushButton, QProgressBar, QTableWidget, 
    QTableWidgetItem, QHeaderView, QStatusBar, QMessageBox,
    QFrame, QStackedWidget, QButtonGroup, QGridLayout, QMenu, QDialog,
    QPlainTextEdit, QFileDialog, QLineEdit, QComboBox, QListWidget,
    QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSlot, QTimer
from PyQt6.QtGui import QIcon, QFont, QPixmap, QImage, QAction

from core.app_state import AppState
from core.config_importer import ConfigImporter
from core.subscription_manager import SubscriptionManager
from config.enterprise_config import EnterpriseConfig
from gui.styles import ModernStyles
from utils.security_validator import SecurityValidator


class ResultTableItem(QTableWidgetItem):
    """Sort numeric result columns numerically instead of lexicographically."""

    SORT_ROLE = int(Qt.ItemDataRole.UserRole) + 1

    def __lt__(self, other):
        left = self.data(self.SORT_ROLE)
        right = other.data(self.SORT_ROLE)
        if left is not None and right is not None:
            return left < right
        return super().__lt__(other)

class MainWindow(QMainWindow):
    """Main GUI Window with Modern Sidebar Layout."""
    
    def __init__(self, 
                 app_state: AppState, 
                 worker_factory, 
                 config: EnterpriseConfig,
                 logger: logging.Logger,
                 pending_uris=None):
        super().__init__()
        self.app_state = app_state
        self.worker_factory = worker_factory
        self.config = config
        self.logger = logger
        self.worker = None
        self.pending_uris = pending_uris if pending_uris is not None else []
        self.importer = ConfigImporter()
        self.security_validator = SecurityValidator(
            max_uri_length=config.MAX_URI_LENGTH,
            protocol_whitelist=config.PROTOCOL_WHITELIST,
            banned_payloads=config.BANNED_PAYLOADS,
            ip_blacklist=config.IP_BLACKLIST,
            domain_blacklist=config.DOMAIN_BLACKLIST,
            logger=logger,
        )
        self.filter_refresh_timer = QTimer(self)
        self.filter_refresh_timer.setSingleShot(True)
        self.filter_refresh_timer.timeout.connect(self.refresh_result_filters)
        
        self.init_ui()
        
    def init_ui(self):
        """Initialize the modern user interface."""
        self.setWindowTitle(f"{self.config.APP_NAME} v{self.config.APP_VERSION}")
        self.setGeometry(100, 100, 1100, 750)
        self.setMinimumSize(900, 640)
        if self.config.ICON_PATH:
            self.setWindowIcon(QIcon(self.config.ICON_PATH))
            
        # Apply Dark Theme
        self.setStyleSheet(ModernStyles.DARK_THEME)
            
        # Main Container
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 1. Sidebar
        self.sidebar = self.create_sidebar()
        main_layout.addWidget(self.sidebar)
        
        # 2. Content Area (Stacked Widget)
        self.content_area = QFrame()
        self.content_area.setObjectName("Content")
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(20, 20, 20, 20)
        
        self.pages = QStackedWidget()
        content_layout.addWidget(self.pages)
        
        # Create Pages
        self.dashboard_page = self.create_dashboard_page()
        self.scan_page = self.create_scan_page()
        self.results_page = self.create_results_page()
        
        self.pages.addWidget(self.dashboard_page)
        self.pages.addWidget(self.scan_page)
        self.pages.addWidget(self.results_page)
        
        main_layout.addWidget(self.content_area)
        
        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

    def create_sidebar(self):
        """Creates the left navigation sidebar."""
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 20, 0, 20)
        layout.setSpacing(5)
        
        # App Title in Sidebar
        title = QLabel("V2Ray Tester")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        title.setStyleSheet("color: white; padding-left: 20px; margin-bottom: 20px;")
        layout.addWidget(title)
        
        # Navigation Buttons
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        
        btn_dashboard = self.create_nav_btn("Dashboard", 0)
        btn_scan = self.create_nav_btn("Scan & Test", 1)
        btn_results = self.create_nav_btn("Results Table", 2)
        
        layout.addWidget(btn_dashboard)
        layout.addWidget(btn_scan)
        layout.addWidget(btn_results)
        
        layout.addStretch()
        
        # Version Label
        version = QLabel(f"v{self.config.APP_VERSION}")
        version.setStyleSheet("color: #666; padding-left: 20px;")
        layout.addWidget(version)
        
        # Set default
        btn_dashboard.setChecked(True)
        
        return sidebar

    def create_nav_btn(self, text, index):
        """Helper to create sidebar buttons."""
        btn = QPushButton(text)
        btn.setObjectName("SidebarBtn")
        btn.setCheckable(True)
        btn.clicked.connect(lambda: self.pages.setCurrentIndex(index))
        self.nav_group.addButton(btn)
        return btn

    def create_dashboard_page(self):
        """Creates the Dashboard page with summary cards."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        title = QLabel("Dashboard")
        title.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
        layout.addWidget(title)
        subtitle = QLabel("A clear overview of your imported and tested configurations.")
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(subtitle)
        
        # Cards Layout
        cards_layout = QGridLayout()
        
        self.card_total = self.create_info_card("Total Configs", "0")
        self.card_working = self.create_info_card("Working", "0")
        self.card_avg_ping = self.create_info_card("Avg Ping", "-")
        self.card_avg_download = self.create_info_card("Avg Download", "-")
        self.card_success = self.create_info_card("Success Rate", "0%")
        
        cards_layout.addWidget(self.card_total, 0, 0)
        cards_layout.addWidget(self.card_working, 0, 1)
        cards_layout.addWidget(self.card_avg_ping, 0, 2)
        cards_layout.addWidget(self.card_avg_download, 1, 0)
        cards_layout.addWidget(self.card_success, 1, 1)
        
        layout.addLayout(cards_layout)
        layout.addStretch()
        return page

    def create_info_card(self, title_text, value_text):
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        
        t = QLabel(title_text)
        t.setObjectName("CardTitle")
        v = QLabel(value_text)
        v.setObjectName("CardValue")
        
        layout.addWidget(t)
        layout.addWidget(v)
        return card

    def create_scan_page(self):
        """Creates the Scan page with controls."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        title = QLabel("Scan Configuration")
        title.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
        layout.addWidget(title)
        
        # Controls Container
        controls = QFrame()
        controls.setObjectName("Card")
        c_layout = QHBoxLayout(controls)
        
        self.start_btn = QPushButton("Start New Scan")
        self.start_btn.setObjectName("ActionBtn")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.clicked.connect(self.start_test)
        
        self.stop_btn = QPushButton("Stop Scanning")
        self.stop_btn.setObjectName("StopBtn")
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.clicked.connect(self.stop_test)
        self.stop_btn.setEnabled(False)
        
        c_layout.addWidget(self.start_btn)
        c_layout.addWidget(self.stop_btn)
        layout.addWidget(controls)

        import_card = QFrame()
        import_card.setObjectName("Card")
        import_layout = QVBoxLayout(import_card)
        import_header = QHBoxLayout()
        import_title = QLabel("Import configurations")
        import_title.setObjectName("SectionTitle")
        self.import_count_label = QLabel("0 queued")
        self.import_count_label.setObjectName("MutedLabel")
        import_header.addWidget(import_title)
        import_header.addStretch()
        import_header.addWidget(self.import_count_label)
        import_layout.addLayout(import_header)

        self.import_editor = QPlainTextEdit()
        self.import_editor.setObjectName("ImportEditor")
        self.import_editor.setPlaceholderText(
            "Paste VLESS, VMess, Trojan, or Shadowsocks links, or a Base64 subscription. "
            "One configuration per line."
        )
        self.import_editor.setMaximumBlockCount(20000)
        self.import_editor.setMinimumHeight(120)
        import_layout.addWidget(self.import_editor)

        import_actions = QHBoxLayout()
        self.queue_import_btn = QPushButton("Add pasted configs")
        self.queue_import_btn.setObjectName("ActionBtn")
        self.queue_import_btn.clicked.connect(self.import_pasted_configs)
        self.open_import_btn = QPushButton("Import text file")
        self.open_import_btn.clicked.connect(self.import_config_file)
        self.clear_import_btn = QPushButton("Clear input")
        self.clear_import_btn.clicked.connect(self.import_editor.clear)
        import_actions.addWidget(self.queue_import_btn)
        import_actions.addWidget(self.open_import_btn)
        import_actions.addWidget(self.clear_import_btn)
        import_actions.addStretch()
        import_layout.addLayout(import_actions)

        self.pending_list = QListWidget()
        self.pending_list.setMaximumHeight(96)
        self.pending_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        import_layout.addWidget(self.pending_list)
        pending_actions = QHBoxLayout()
        self.remove_pending_btn = QPushButton("Remove selected")
        self.remove_pending_btn.clicked.connect(self.remove_pending_configs)
        pending_actions.addWidget(self.remove_pending_btn)
        pending_actions.addStretch()
        import_layout.addLayout(pending_actions)
        layout.addWidget(import_card)
        
        # Progress Section
        layout.addSpacing(20)
        self.status_label = QLabel("Ready to scan")
        self.status_label.setStyleSheet("font-size: 16px; color: #cccccc;")
        layout.addWidget(self.status_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimumHeight(20)
        layout.addWidget(self.progress_bar)
        
        layout.addStretch()
        return page

    def create_results_page(self):
        """Creates the Results page with the table."""
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Scan Results")
        title.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
        layout.addWidget(title)

        toolbar = QHBoxLayout()
        self.results_search = QLineEdit()
        self.results_search.setPlaceholderText("Search address, protocol, or country…")
        self.results_search.textChanged.connect(self.filter_results)
        self.protocol_filter = QComboBox()
        self.protocol_filter.addItem("All protocols")
        self.protocol_filter.currentTextChanged.connect(self.filter_results)
        self.results_count = QLabel("0 results")
        self.results_count.setObjectName("MutedLabel")
        toolbar.addWidget(self.results_search, 1)
        toolbar.addWidget(self.protocol_filter)
        toolbar.addWidget(self.results_count)
        layout.addLayout(toolbar)
        
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(
            ["Protocol", "Address", "Ping (ms)", "Jitter (ms)", "Download (Mbps)",
             "Upload (Mbps)", "Country", "Status"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setSortingEnabled(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        self.table.cellDoubleClicked.connect(self.show_result_details)
        
        layout.addWidget(self.table)

        result_actions = QHBoxLayout()
        self.export_selected_btn = QPushButton("Export selected JSON")
        self.export_selected_btn.clicked.connect(self.export_selected_results)
        self.copy_selected_btn = QPushButton("Copy selected links")
        self.copy_selected_btn.clicked.connect(self.copy_selected_links)
        self.export_all_btn = QPushButton("Export all JSON")
        self.export_all_btn.clicked.connect(self.export_all_results)
        self.generate_subscriptions_btn = QPushButton("Generate subscriptions")
        self.generate_subscriptions_btn.setObjectName("ActionBtn")
        self.generate_subscriptions_btn.clicked.connect(self.generate_subscriptions)
        self.delete_results_btn = QPushButton("Remove selected")
        self.delete_results_btn.clicked.connect(self.remove_selected_results)
        self.delete_results_btn.setEnabled(False)
        result_actions.addWidget(self.export_selected_btn)
        result_actions.addWidget(self.copy_selected_btn)
        result_actions.addWidget(self.export_all_btn)
        result_actions.addWidget(self.generate_subscriptions_btn)
        result_actions.addStretch()
        result_actions.addWidget(self.delete_results_btn)
        layout.addLayout(result_actions)
        return page

    def show_context_menu(self, position):
        """Shows context menu for table rows."""
        index = self.table.indexAt(position)
        if not index.isValid():
            return
        if not self.table.selectionModel().isRowSelected(index.row(), index.parent()):
            self.table.selectRow(index.row())
        menu = QMenu()
        copy_action = QAction("Copy Link", self)
        qr_action = QAction("Show QR Code", self)
        remove_action = QAction("Remove selected result", self)
        
        menu.addAction(copy_action)
        menu.addAction(qr_action)
        menu.addSeparator()
        menu.addAction(remove_action)
        
        action = menu.exec(self.table.viewport().mapToGlobal(position))
        
        if action == copy_action:
            self.copy_link()
        elif action == qr_action:
            self.show_qr_code()
        elif action == remove_action:
            self.remove_selected_results()

    def get_selected_uri(self):
        """Helper to get URI from selected row."""
        row = self.table.currentRow()
        if row >= 0:
            item = self.table.item(row, 0)
            if item:
                result = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(result, dict):
                    return result.get("uri")
                return result
        return None

    def get_selected_results(self):
        """Return unique result records for all selected table rows."""
        results = []
        seen_rows = set()
        for index in self.table.selectionModel().selectedRows():
            row = index.row()
            if row in seen_rows:
                continue
            seen_rows.add(row)
            item = self.table.item(row, 0)
            if item:
                result = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(result, dict):
                    results.append(result)
        return results

    def copy_link(self):
        uri = self.get_selected_uri()
        if uri:
            QApplication.clipboard().setText(uri)
            self.status_bar.showMessage("Link copied to clipboard!", 3000)

    def copy_selected_links(self):
        uris = [result.get("uri") for result in self.get_selected_results()]
        uris = [uri for uri in uris if isinstance(uri, str) and uri]
        if not uris:
            self.status_bar.showMessage("Select one or more configurations with links.", 4000)
            return
        QApplication.clipboard().setText("\n".join(uris))
        self.status_bar.showMessage(f"Copied {len(uris)} configuration links.", 4000)

    def show_result_details(self, row, _column):
        item = self.table.item(row, 0)
        result = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not isinstance(result, dict):
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Configuration details")
        dialog.resize(640, 480)
        layout = QVBoxLayout(dialog)
        details = QPlainTextEdit()
        details.setReadOnly(True)
        details.setPlainText(json.dumps(result, ensure_ascii=False, indent=2))
        layout.addWidget(details)
        actions = QHBoxLayout()
        copy_button = QPushButton("Copy link")
        copy_button.clicked.connect(
            lambda: QApplication.clipboard().setText(uri)
        )
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        uri = result.get("uri") or ""
        copy_button.setEnabled(bool(uri))
        actions.addStretch()
        actions.addWidget(copy_button)
        actions.addWidget(close_button)
        layout.addLayout(actions)
        dialog.exec()

    def show_qr_code(self):
        uri = self.get_selected_uri()
        if not uri:
            return
            
        # Generate QR
        try:
            qr = qrcode.QRCode(box_size=8, border=3)
            qr.add_data(uri)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
        except (ValueError, qrcode.exceptions.DataOverflowError) as error:
            QMessageBox.warning(self, "QR Code unavailable", f"This configuration is too large for a QR code: {error}")
            return
        
        # Convert to QPixmap
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        qimg = QImage.fromData(buffer.getvalue())
        pixmap = QPixmap.fromImage(qimg)
        
        # Show Dialog
        dialog = QDialog(self)
        dialog.setWindowTitle("QR Code")
        dialog.setMinimumSize(360, 360)
        dialog.resize(400, 400)
        layout = QVBoxLayout(dialog)
        
        label = QLabel()
        label.setPixmap(pixmap.scaled(350, 350, Qt.AspectRatioMode.KeepAspectRatio))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)

        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        
        dialog.exec()

    # --- Logic Methods ---

    def start_test(self):
        if self.app_state.is_running:
            return
            
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.delete_results_btn.setEnabled(False)
        self._set_import_enabled(False)
        self.app_state.results.clear()
        self.filter_refresh_timer.stop()
        self.table.setRowCount(0)
        self.table.setSortingEnabled(False)
        self.results_search.clear()
        self.protocol_filter.setCurrentIndex(0)
        self.progress_bar.setValue(0)
        self.pages.setCurrentIndex(1) # Switch to Scan page
        
        # Reset Dashboard
        self.update_dashboard_card(self.card_total, "0")
        self.update_dashboard_card(self.card_working, "0")
        self.update_dashboard_card(self.card_avg_ping, "-")
        self.update_dashboard_card(self.card_avg_download, "-")
        self.update_dashboard_card(self.card_success, "0%")
        self.refresh_result_filters()
        
        self.worker = self.worker_factory()
        self.worker.update_progress.connect(self.update_progress)
        self.worker.update_status.connect(self.update_status)
        self.worker.result_ready.connect(self.add_result)
        self.worker.finished.connect(self.on_finished)
        self.worker.current_test.connect(self.update_current_test)
        
        self.worker.start()
        
    def stop_test(self):
        if self.app_state.is_running:
            self.app_state.stop_signal.set()
            self.status_label.setText("Stopping...")
            self.stop_btn.setEnabled(False)
            
    @pyqtSlot(int)
    def update_progress(self, value):
        if self.app_state.total > 0:
            percent = int((value / self.app_state.total) * 100)
            self.progress_bar.setValue(percent)
            # Update Dashboard Total
            self.update_dashboard_card(self.card_total, str(self.app_state.total))
            self.update_dashboard_card(
                self.card_success,
                f"{(self.app_state.found / value * 100):.1f}%" if value else "0%",
            )
            
    @pyqtSlot(str)
    def update_status(self, text):
        self.status_label.setText(text)
        
    @pyqtSlot(str)
    def update_current_test(self, text):
        self.status_bar.showMessage(f"Testing: {text}")
        
    @pyqtSlot(dict)
    def add_result(self, result):
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        values = [
            str(result.get("protocol", "Unknown")),
            str(result.get("address", "Unknown")),
            result.get("ping", 0),
            result.get("jitter", 0),
            result.get("download_speed", 0),
            result.get("upload_speed", 0),
            str(result.get("country", "Unknown")),
            "Working",
        ]
        for column, value in enumerate(values):
            display = f"{value:.2f}" if isinstance(value, float) else str(value)
            item = ResultTableItem(display)
            if column == 0:
                item.setData(Qt.ItemDataRole.UserRole, result)
            if column in (2, 3, 4, 5):
                try:
                    item.setData(ResultTableItem.SORT_ROLE, float(value))
                except (TypeError, ValueError):
                    item.setData(ResultTableItem.SORT_ROLE, 0.0)
            self.table.setItem(row, column, item)
        # Update Dashboard Working Count
        self.update_dashboard_card(self.card_working, str(self.app_state.found))
        self.update_dashboard_card(
            self.card_avg_ping,
            f"{self.app_state.stats['avg_ping']:.0f} ms",
        )
        self.update_dashboard_card(
            self.card_avg_download,
            f"{self.app_state.stats['avg_download']:.2f} Mbps",
        )
        self.filter_refresh_timer.start(120)
        
    @pyqtSlot()
    def on_finished(self):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.delete_results_btn.setEnabled(True)
        self._set_import_enabled(True)
        self.status_label.setText("Finished.")
        self.status_bar.showMessage("Ready")
        self.filter_refresh_timer.stop()
        self.refresh_result_filters()
        self.table.setSortingEnabled(True)
        
        self.status_bar.showMessage(
            f"Completed: {self.app_state.found} working out of {self.app_state.total}.",
            8000,
        )
        
        # Switch to results page automatically
        self.pages.setCurrentIndex(2)

    def update_dashboard_card(self, card_widget, value):
        """Helper to update card value."""
        # Find the value label (2nd item in layout)
        value_label = card_widget.findChild(QLabel, "CardValue")
        if value_label:
            value_label.setText(value)

    def import_pasted_configs(self):
        self._queue_import_text(self.import_editor.toPlainText(), "Pasted input")

    def _set_import_enabled(self, enabled):
        self.import_editor.setReadOnly(not enabled)
        self.queue_import_btn.setEnabled(enabled)
        self.open_import_btn.setEnabled(enabled)
        self.clear_import_btn.setEnabled(enabled)
        self.remove_pending_btn.setEnabled(enabled)
        self.pending_list.setEnabled(enabled)

    def import_config_file(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Import subscription or config links",
            "",
            "Text files (*.txt *.conf *.list *.json);;All files (*)",
        )
        if not file_name:
            return
        try:
            report = self.importer.parse_file(file_name)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Import failed", str(error))
            return
        self._queue_import_report(report, Path(file_name).name)

    def _queue_import_text(self, text, label):
        try:
            report = self.importer.parse_text(text)
        except (TypeError, ValueError) as error:
            QMessageBox.warning(self, "Import failed", str(error))
            return
        self._queue_import_report(report, label)

    def _queue_import_report(self, report, label):
        accepted = [
            uri for uri in report.uris
            if self.security_validator.validate_uri(uri)
        ]
        existing = set(self.pending_uris)
        new_uris = [uri for uri in accepted if uri not in existing]
        duplicates = report.duplicates + len(accepted) - len(new_uris)
        self.pending_uris.extend(new_uris)
        for uri in new_uris:
            self.pending_list.addItem(uri)
        self.import_count_label.setText(f"{len(self.pending_uris)} queued")
        rejected = len(report.uris) - len(accepted)
        self.status_bar.showMessage(
            f"{label}: added {len(new_uris)}, duplicate {duplicates}, rejected {rejected}, "
            f"unrecognized lines {report.skipped_lines}.",
            10000,
        )

    def remove_pending_configs(self):
        selected = sorted(
            {self.pending_list.row(item) for item in self.pending_list.selectedItems()},
            reverse=True,
        )
        for row in selected:
            self.pending_list.takeItem(row)
            self.pending_uris.pop(row)
        self.import_count_label.setText(f"{len(self.pending_uris)} queued")

    def filter_results(self, *_):
        search = self.results_search.text().strip().casefold()
        protocol = self.protocol_filter.currentText()
        visible = 0
        for row in range(self.table.rowCount()):
            values = [
                self.table.item(row, column).text().casefold()
                for column in (0, 1, 6)
                if self.table.item(row, column)
            ]
            matches_search = not search or any(search in value for value in values)
            matches_protocol = protocol == "All protocols" or values[0] == protocol.casefold()
            hidden = not (matches_search and matches_protocol)
            self.table.setRowHidden(row, hidden)
            visible += not hidden
        self.results_count.setText(f"{visible} / {self.table.rowCount()} results")

    def refresh_result_filters(self):
        current = self.protocol_filter.currentText()
        protocols = sorted({
            str(result.get("protocol", "Unknown"))
            for result in self.app_state.results
        })
        self.protocol_filter.blockSignals(True)
        self.protocol_filter.clear()
        self.protocol_filter.addItem("All protocols")
        self.protocol_filter.addItems(protocols)
        index = self.protocol_filter.findText(current)
        self.protocol_filter.setCurrentIndex(max(0, index))
        self.protocol_filter.blockSignals(False)
        self.filter_results()

    def remove_selected_results(self):
        if self.app_state.is_running:
            self.status_bar.showMessage("Wait for the scan to finish before removing results.", 4000)
            return
        selected = self.get_selected_results()
        if not selected:
            return
        selected_ids = {id(result) for result in selected}
        self.app_state.results[:] = [
            result for result in self.app_state.results
            if id(result) not in selected_ids
        ]
        self.table.setSortingEnabled(False)
        for row in range(self.table.rowCount() - 1, -1, -1):
            item = self.table.item(row, 0)
            result = item.data(Qt.ItemDataRole.UserRole) if item else None
            if isinstance(result, dict) and id(result) in selected_ids:
                self.table.removeRow(row)
        self.table.setSortingEnabled(True)
        self.app_state.found = len(self.app_state.results)
        self.app_state.stats["total_success"] = self.app_state.found
        if self.app_state.results:
            self.app_state.stats["avg_ping"] = sum(
                result.get("ping", 0) for result in self.app_state.results
            ) / self.app_state.found
            self.app_state.stats["avg_download"] = sum(
                result.get("download_speed", 0) for result in self.app_state.results
            ) / self.app_state.found
        else:
            self.app_state.stats["avg_ping"] = 0
            self.app_state.stats["avg_download"] = 0
        self.update_dashboard_card(self.card_working, str(self.app_state.found))
        self.update_dashboard_card(
            self.card_avg_ping,
            f"{self.app_state.stats['avg_ping']:.0f} ms" if self.app_state.found else "-",
        )
        self.update_dashboard_card(
            self.card_avg_download,
            f"{self.app_state.stats['avg_download']:.2f} Mbps" if self.app_state.found else "-",
        )
        self.update_dashboard_card(
            self.card_success,
            f"{(self.app_state.found / self.app_state.progress * 100):.1f}%"
            if self.app_state.progress else "0%",
        )
        self.refresh_result_filters()

    def _save_results(self, results):
        if not results:
            self.status_bar.showMessage("There are no results to export.", 4000)
            return
        file_name, _ = QFileDialog.getSaveFileName(
            self, "Export tested configurations", "v2ray-results.json", "JSON files (*.json)"
        )
        if not file_name:
            return
        target = Path(file_name)
        if target.suffix.lower() != ".json":
            target = target.with_suffix(".json")
        temporary_path = None
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=target.parent, delete=False
            ) as output:
                temporary_path = output.name
                json.dump(results, output, ensure_ascii=False, indent=2)
            os.replace(temporary_path, target)
            temporary_path = None
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(self, "Export failed", str(error))
            return
        finally:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError as cleanup_error:
                    self.logger.warning("Could not remove temporary export: %s", cleanup_error)
        self.status_bar.showMessage(f"Exported {len(results)} configurations to {target}.", 8000)

    def export_selected_results(self):
        self._save_results(self.get_selected_results())

    def export_all_results(self):
        self._save_results(self.app_state.results.copy())

    def generate_subscriptions(self):
        if not self.app_state.results:
            self.status_bar.showMessage("There are no tested configurations to export.", 4000)
            return
        try:
            manager = SubscriptionManager(str(Path(self.config.DATA_DIR) / "subscriptions"))
            manager.generate_all_formats(self.app_state.results)
        except (OSError, ValueError, TypeError) as error:
            QMessageBox.critical(self, "Subscription export failed", str(error))
            return
        self.status_bar.showMessage(
            f"Generated subscription formats in {Path(self.config.DATA_DIR) / 'subscriptions'}.",
            8000,
        )
