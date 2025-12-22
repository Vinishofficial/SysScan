import sys
import subprocess
import psutil
import wmi
import ctypes

try:
    import qtawesome as qta
except ImportError:
    print("Error: qtawesome library not found. This is required for icons.")
    print("Please install it by running: pip install qtawesome")
    sys.exit()

from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QLabel, 
                             QProgressBar, QPushButton, QListWidget, QListWidgetItem,
                             QHBoxLayout, QFrame)
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QSize
from PyQt5.QtGui import QFont, QColor

# --- Admin Privilege Check ---
def is_admin():
    """Checks if the script is running with administrator privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

# --- Custom Widget for Detailed List Items ---
class StatusItemWidget(QWidget):
    """A custom widget to display detailed status for each hardware component."""
    def __init__(self, component_icon, component_name):
        super().__init__()
        self.setObjectName("statusItem")
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(15)

        # Main hardware icon (e.g., CPU, RAM)
        self.component_icon_label = QLabel()
        icon = qta.icon(component_icon, color='#E0E0E0', color_disabled='#555555')
        self.component_icon_label.setPixmap(icon.pixmap(QSize(24, 24)))
        
        # Component name and status message
        text_layout = QVBoxLayout()
        text_layout.setSpacing(0)
        self.name_label = QLabel(f"<b>{component_name}</b>")
        self.name_label.setObjectName("componentName")
        self.message_label = QLabel("<i>Pending check...</i>")
        self.message_label.setObjectName("componentMessage")
        text_layout.addWidget(self.name_label)
        text_layout.addWidget(self.message_label)

        # Status icon (spinner, check, error)
        self.status_icon_label = QLabel()
        
        layout.addWidget(self.component_icon_label)
        layout.addLayout(text_layout, 1)
        layout.addWidget(self.status_icon_label)

    def set_status(self, status, message):
        """Updates the widget with the check result."""
        self.message_label.setText(message)
        
        status_map = {
            "OK": ('fa5s.check-circle', '#28A745'),
            "Warning": ('fa5s.exclamation-triangle', '#FFC107'),
            "Error": ('fa5s.times-circle', '#DC3545')
        }
        
        if status in status_map:
            icon_name, color = status_map[status]
            icon = qta.icon(icon_name, color=color)
            self.status_icon_label.setPixmap(icon.pixmap(QSize(22, 22)))
        # Clear any animations
        if hasattr(self, 'spinner_animation'):
            self.spinner_animation.stop()

# --- Hardware Check Functions ---
def check_bios():
    try:
        c = wmi.WMI()
        bios = c.Win32_BIOS()[0]
        return "OK", f"Version: {bios.SMBIOSBIOSVersion}"
    except Exception: return "Error", "Could not retrieve BIOS information."

def check_motherboard():
    try:
        c = wmi.WMI()
        board = c.Win32_BaseBoard()[0]
        return "OK", f"{board.Manufacturer} {board.Product}"
    except Exception: return "Error", "Could not retrieve motherboard details."

def check_cpu():
    try:
        c = wmi.WMI()
        cpu = c.Win32_Processor()[0]
        return "OK", f"{cpu.Name.strip()}"
    except Exception: return "Error", "Could not retrieve CPU details."

def check_ram():
    try:
        mem = psutil.virtual_memory()
        total_gb = mem.total / (1024**3)
        return "OK", f"{total_gb:.2f} GB Total Installed"
    except Exception: return "Error", "Could not read memory information."

def check_gpu():
    try:
        c = wmi.WMI()
        # Query for all video controllers and find the primary one if possible
        gpus = c.Win32_VideoController()
        if gpus:
            return "OK", gpus[0].Name
        return "Error", "No GPU detected."
    except Exception: return "Error", "Could not detect primary GPU."

def check_storage():
    try:
        partitions = psutil.disk_partitions()
        if not partitions: return "Warning", "No storage drives found."
        drive_count = len({p.device.split('\\')[0] for p in partitions})
        return "OK", f"{drive_count} Drive(s) Detected"
    except Exception: return "Error", "Failed to check storage devices."

def check_network():
    try:
        c = wmi.WMI()
        # Look for adapters that are physically connected
        adapters = c.Win32_NetworkAdapter(NetConnectionStatus=2)
        if adapters: return "OK", f"{len(adapters)} Adapter(s) Connected"
        return "Warning", "No active network connection"
    except Exception: return "Error", "Failed to check network adapters."

# --- Configuration ---
COMPONENTS_TO_SCAN = [
    {"name": "System BIOS", "func": check_bios, "icon": "fa5s.digital-tachograph"},
    {"name": "Motherboard", "func": check_motherboard, "icon": "fa5s.server"},
    {"name": "Processor (CPU)", "func": check_cpu, "icon": "fa5s.microchip"},
    {"name": "Memory (RAM)", "func": check_ram, "icon": "fa5s.memory"},
    {"name": "Graphics (GPU)", "func": check_gpu, "icon": "fa5s.gamepad"},
    {"name": "Storage Drives", "func": check_storage, "icon": "fa5s.hdd"},
    {"name": "Network Adapters", "func": check_network, "icon": "fa5s.network-wired"},
]
SCAN_INTERVAL_MS = 600 

# --- Main Scanner Window ---
class ScannerWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.current_component_index = 0
        self.errors_found = False
        self.init_ui()
        self.setup_timer()

    def init_ui(self):
        self.setWindowTitle("System Integrity Scanner")
        self.setFixedSize(600, 500)
        
        self.setStyleSheet("""
            QWidget {
                background-color: #1A1A1A;
                color: #E0E0E0;
                font-family: 'Segoe UI', sans-serif;
            }
            QProgressBar {
                border: none;
                border-radius: 5px;
                text-align: center;
                font-size: 12px;
                color: #FFFFFF;
                background-color: #333333;
            }
            QProgressBar::chunk {
                background-color: #007BFF; /* Professional Blue */
                border-radius: 5px;
            }
            QLabel#title {
                font-size: 22px;
                font-weight: bold;
                color: #FFFFFF;
            }
            QListWidget {
                background-color: #212121;
                border: 1px solid #333333;
                border-radius: 5px;
                outline: 0;
            }
            QWidget#statusItem {
                border-bottom: 1px solid #333333;
            }
            QLabel#componentName { font-size: 15px; color: #FFFFFF; }
            QLabel#componentMessage { font-size: 13px; color: #AAAAAA; }
            QPushButton {
                color: #FFFFFF;
                font-weight: bold;
                font-size: 15px;
                padding: 12px;
                border-radius: 5px;
                border: none;
            }
            QPushButton#scanButton { background-color: #007BFF; }
            QPushButton#scanButton:hover { background-color: #0056b3; }
            QPushButton#scanButton:disabled { background-color: #424242; color: #757575; }
            QPushButton#specButton { background-color: #28A745; } /* Green */
            QPushButton#specButton:hover { background-color: #218838; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(18)

        title_label = QLabel("Hardware Integrity Check")
        title_label.setObjectName("title")
        title_label.setAlignment(Qt.AlignCenter)
        
        self.status_list = QListWidget()
        self.status_list.setSpacing(0)
        self.status_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.status_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        
        button_layout = QHBoxLayout()
        self.scan_button = QPushButton("Start Hardware Scan")
        self.scan_button.setObjectName("scanButton")
        self.scan_button.clicked.connect(self.start_scan)
        
        self.spec_viewer_button = QPushButton("View System Specs")
        self.spec_viewer_button.setObjectName("specButton")
        self.spec_viewer_button.clicked.connect(self.launch_main_app)
        self.spec_viewer_button.hide()

        button_layout.addWidget(self.scan_button)
        button_layout.addWidget(self.spec_viewer_button)

        layout.addWidget(title_label)
        layout.addWidget(self.status_list, 1)
        layout.addWidget(self.progress_bar)
        layout.addLayout(button_layout)

    def setup_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_scan_progress)

    def start_scan(self):
        self.scan_button.setEnabled(False)
        self.status_list.clear()
        self.errors_found = False
        self.current_component_index = 0
        self.progress_bar.setValue(0)
        self.spec_viewer_button.hide()
        self.scan_button.show()
        
        # Pre-populate list with all items in a 'pending' state
        for component in COMPONENTS_TO_SCAN:
            item = QListWidgetItem(self.status_list)
            widget = StatusItemWidget(component["icon"], component["name"])
            item.setSizeHint(widget.sizeHint())
            self.status_list.addItem(item)
            self.status_list.setItemWidget(item, widget)

        self.timer.start(SCAN_INTERVAL_MS)

    def update_scan_progress(self):
        if self.current_component_index < len(COMPONENTS_TO_SCAN):
            component_info = COMPONENTS_TO_SCAN[self.current_component_index]
            item = self.status_list.item(self.current_component_index)
            widget = self.status_list.itemWidget(item)
            
            # Start spinner animation
            spinner_animation = qta.Spin(widget.status_icon_label)
            spinner_icon = qta.icon('fa5s.spinner', color='#007BFF', animation=spinner_animation)
            widget.status_icon_label.setPixmap(spinner_icon.pixmap(QSize(22, 22)))
            widget.spinner_animation = spinner_animation
            
            # Perform check
            status, message = component_info["func"]()
            widget.set_status(status, message)
            
            if status == "Error": self.errors_found = True

            # Update progress bar
            progress_value = int(((self.current_component_index + 1) / len(COMPONENTS_TO_SCAN)) * 100)
            self.animation = QPropertyAnimation(self.progress_bar, b"value")
            self.animation.setDuration(SCAN_INTERVAL_MS)
            self.animation.setStartValue(self.progress_bar.value())
            self.animation.setEndValue(progress_value)
            self.animation.setEasingCurve(QEasingCurve.InOutCubic)
            self.animation.start()

            self.current_component_index += 1
        else:
            self.timer.stop()
            self.scan_button.setEnabled(True)
            self.scan_button.hide()
            self.spec_viewer_button.show()

    def launch_main_app(self):
        print("Scanner: Launching main application (app.py)...")
        try:
            subprocess.Popen([sys.executable, 'app.py'])
            self.close()
        except FileNotFoundError:
            print("Error: app.py not found in directory.")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    if is_admin():
        # If already admin, run the app
        app = QApplication(sys.argv)
        window = ScannerWindow()
        window.show()
        sys.exit(app.exec_())
    else:
        # Re-run the script with admin rights
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
