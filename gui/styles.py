
class ModernStyles:
    DARK_THEME = """
    QMainWindow {
        background-color: #1e1e1e;
        color: #ffffff;
    }
    QWidget {
        background-color: #1e1e1e;
        color: #ffffff;
        font-family: "Segoe UI", "Roboto", sans-serif;
        font-size: 14px;
    }
    
    /* Sidebar */
    QFrame#Sidebar {
        background-color: #252526;
        border-right: 1px solid #333333;
        min-width: 200px;
        max-width: 200px;
    }
    QPushButton#SidebarBtn {
        background-color: transparent;
        color: #cccccc;
        border: none;
        text-align: left;
        padding: 15px 20px;
        font-size: 15px;
        border-left: 3px solid transparent;
    }
    QPushButton#SidebarBtn:hover {
        background-color: #2a2d2e;
        color: #ffffff;
    }
    QPushButton#SidebarBtn:focus {
        border: 1px solid #3794ff;
    }
    QPushButton#SidebarBtn:checked {
        background-color: #37373d;
        color: #ffffff;
        border-left: 3px solid #007acc;
        font-weight: bold;
    }
    
    /* Content Area */
    QFrame#Content {
        background-color: #1e1e1e;
    }
    
    /* Buttons */
    QPushButton#ActionBtn {
        background-color: #007acc;
        color: white;
        border: none;
        padding: 8px 16px;
        border-radius: 4px;
        font-weight: bold;
    }
    QPushButton#ActionBtn:hover {
        background-color: #0062a3;
    }
    QPushButton#ActionBtn:disabled {
        background-color: #333333;
        color: #888888;
    }
    QPushButton#StopBtn {
        background-color: #d32f2f;
        color: white;
        border: none;
        padding: 8px 16px;
        border-radius: 4px;
        font-weight: bold;
    }
    QPushButton#StopBtn:hover {
        background-color: #b71c1c;
    }
    QPushButton#StopBtn:disabled {
        background-color: #3a2a2a;
        color: #888888;
    }

    QLineEdit, QPlainTextEdit, QListWidget, QComboBox {
        background-color: #202020;
        color: #f0f0f0;
        border: 1px solid #454545;
        border-radius: 5px;
        padding: 7px;
        selection-background-color: #094771;
    }
    QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus, QComboBox:focus {
        border: 1px solid #3794ff;
    }
    QPushButton {
        background-color: #333333;
        color: #e5e5e5;
        border: 1px solid #454545;
        border-radius: 5px;
        padding: 7px 12px;
    }
    QPushButton:hover {
        background-color: #424242;
    }
    QPushButton:disabled {
        color: #777777;
        background-color: #292929;
    }
    QLabel#PageSubtitle, QLabel#MutedLabel {
        color: #a0a0a0;
    }
    QLabel#SectionTitle {
        font-size: 16px;
        font-weight: bold;
    }
    
    /* Table */
    QTableWidget {
        background-color: #252526;
        gridline-color: #333333;
        border: none;
        selection-background-color: #094771;
        selection-color: white;
        outline: none;
    }
    QTableWidget::item {
        padding: 5px;
        border-bottom: 1px solid #303030;
    }
    QTableWidget::item:selected {
        background-color: #094771;
    }
    QHeaderView::section {
        background-color: #333333;
        color: #cccccc;
        padding: 5px;
        border: none;
        border-right: 1px solid #252526;
        border-bottom: 1px solid #252526;
    }
    QTableCornerButton::section {
        background-color: #333333;
    }
    
    /* Progress Bar */
    QProgressBar {
        border: none;
        background-color: #333333;
        height: 10px;
        border-radius: 5px;
        text-align: center;
    }
    QProgressBar::chunk {
        background-color: #007acc;
        border-radius: 5px;
    }
    QStatusBar {
        background-color: #252526;
        color: #cccccc;
        border-top: 1px solid #333333;
    }
    
    /* Cards/Panels */
    QFrame#Card {
        background-color: #252526;
        border-radius: 8px;
        padding: 15px;
    }
    QLabel#CardTitle {
        font-size: 12px;
        color: #aaaaaa;
        font-weight: bold;
    }
    QLabel#CardValue {
        font-size: 24px;
        color: #ffffff;
        font-weight: bold;
    }
    """
