import sys
import platform
import psutil
import subprocess
import shutil
import re
from functools import lru_cache
from PyQt5.QtWidgets import (QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget,
                            QScrollArea, QHBoxLayout, QFrame, QListWidget,
                            QStackedWidget, QListWidgetItem, QProgressBar, QPushButton,
                            QMessageBox, QLineEdit, QSplashScreen, QComboBox)
from PyQt5.QtGui import QFont, QIcon, QColor, QPixmap, QPainter
from PyQt5.QtCore import Qt, QSize, QEasingCurve, QPropertyAnimation, QTimer, QThread, pyqtSignal

# Optional imports with graceful fallback
try:
    import wmi
    WMI_AVAILABLE = True
except ImportError:
    print("Warning: wmi not found. Install with: pip install wmi")
    WMI_AVAILABLE = False

try:
    import qtawesome as qta
    QTA_AVAILABLE = True
except ImportError:
    print("Warning: qtawesome not found. Install with: pip install qtawesome")
    QTA_AVAILABLE = False

try:
    import pynvml
    PYNVML_AVAILABLE = True
except ImportError:
    PYNVML_AVAILABLE = False

# ============= UTILITY FUNCTIONS =============

def fmt_bytes(b):
    """Format bytes to human readable format"""
    if b is None:
        return "N/A"
    try:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if b < 1024.0:
                return f"{b:.2f} {unit}"
            b /= 1024.0
        return f"{b:.2f} PB"
    except:
        return "N/A"

def vendor_from_pnp(pnp):
    """Extract vendor from PNP device ID"""
    if not pnp:
        return None
    m = re.search(r'VEN_?([0-9A-Fa-f]{4})', pnp, re.IGNORECASE)
    if not m:
        return None
    vid = m.group(1).upper()
    vendors = {
        "8086": "Intel",
        "10DE": "NVIDIA",
        "1002": "AMD",
        "1022": "AMD",
        "15AD": "VMware"
    }
    return vendors.get(vid, f"Vendor 0x{vid}")

@lru_cache(maxsize=1)
def get_wmi_instance():
    """Cached WMI instance"""
    if not WMI_AVAILABLE:
        return None
    try:
        return wmi.WMI()
    except Exception as e:
        print(f"Failed to initialize WMI: {e}")
        return None

def detect_gpus():
    """Detect GPU information from multiple sources"""
    results = []
    
    # Try pynvml first (most accurate for NVIDIA)
    if PYNVML_AVAILABLE:
        try:
            pynvml.nvmlInit()
            count = pynvml.nvmlDeviceGetCount()
            for i in range(count):
                try:
                    h = pynvml.nvmlDeviceGetHandleByIndex(i)
                    name = pynvml.nvmlDeviceGetName(h)
                    if isinstance(name, bytes):
                        name = name.decode(errors="ignore")
                    
                    mem = pynvml.nvmlDeviceGetMemoryInfo(h)
                    util = pynvml.nvmlDeviceGetUtilizationRates(h).gpu
                    temp = pynvml.nvmlDeviceGetTemperature(h, 0)
                    driver = pynvml.nvmlSystemGetDriverVersion()
                    if isinstance(driver, bytes):
                        driver = driver.decode(errors="ignore")
                    
                    results.append({
                        "name": name,
                        "driver": driver,
                        "vram_total": int(mem.total),
                        "vram_used": int(mem.used),
                        "util_pct": util,
                        "temp_c": temp,
                        "source": "pynvml"
                    })
                except Exception as e:
                    print(f"Error reading GPU {i}: {e}")
            
            pynvml.nvmlShutdown()
            if results:
                return results
        except Exception as e:
            print(f"pynvml error: {e}")
    
    # Try nvidia-smi
    if shutil.which("nvidia-smi"):
        try:
            cmd = ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version,uuid",
                   "--format=csv,noheader,nounits"]
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=5)
            for line in out.strip().splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 5:
                    name, total_mb, used_mb, driver, uuid = parts[:5]
                    results.append({
                        "name": name,
                        "driver": driver,
                        "vram_total": int(float(total_mb)) * 1024**2,
                        "vram_used": int(float(used_mb)) * 1024**2,
                        "pnp": uuid,
                        "source": "nvidia-smi"
                    })
            if results:
                return results
        except Exception as e:
            print(f"nvidia-smi error: {e}")
    
    # Fallback to WMI
    if WMI_AVAILABLE:
        try:
            c = get_wmi_instance()
            if c:
                for gpu in c.Win32_VideoController():
                    results.append({
                        "name": gpu.Name or "Unknown GPU",
                        "driver": gpu.DriverVersion or "N/A",
                        "vram_total": int(gpu.AdapterRAM) if gpu.AdapterRAM else None,
                        "pnp": gpu.PNPDeviceID,
                        "source": "wmi"
                    })
        except Exception as e:
            print(f"WMI GPU detection error: {e}")
    
    if not results:
        results.append({"name": "No GPU detected", "source": "none"})
    
    return results

# ============= THEME DEFINITIONS =============

THEMES = {
    "Cyberpunk": {
        "main_bg": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0a0015, stop:0.5 #1a0033, stop:1 #0f001f)",
        "sidebar_bg": "rgba(15, 0, 35, 0.95)",
        "sidebar_border": "rgba(255, 0, 255, 0.3)",
        "card_bg": "rgba(30, 0, 60, 0.7)",
        "card_border": "rgba(255, 0, 255, 0.4)",
        "card_hover_bg": "rgba(40, 0, 80, 0.8)",
        "card_hover_border": "rgba(255, 0, 255, 0.6)",
        "primary_color": "#ff00ff",
        "secondary_color": "#00ffff",
        "text_primary": "#ffffff",
        "text_secondary": "#d0a0ff",
        "text_muted": "#a080c0",
        "accent_color": "#ff0080",
        "progress_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff00ff, stop:0.5 #ff0080, stop:1 #ff00ff)",
        "list_selected": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 0, 255, 0.3), stop:1 rgba(255, 0, 128, 0.3))",
        "app_title_color": "#ff00ff"
    },
    "Ocean": {
        "main_bg": "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #001a33, stop:0.5 #003366, stop:1 #002244)",
        "sidebar_bg": "rgba(0, 26, 51, 0.95)",
        "sidebar_border": "rgba(0, 150, 255, 0.3)",
        "card_bg": "rgba(0, 51, 102, 0.7)",
        "card_border": "rgba(0, 150, 255, 0.4)",
        "card_hover_bg": "rgba(0, 70, 140, 0.8)",
        "card_hover_border": "rgba(0, 180, 255, 0.6)",
        "primary_color": "#00bfff",
        "secondary_color": "#00ffcc",
        "text_primary": "#ffffff",
        "text_secondary": "#a0d0ff",
        "text_muted": "#6090c0",
        "accent_color": "#0099ff",
        "progress_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00bfff, stop:0.5 #0099ff, stop:1 #0066cc)",
        "list_selected": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(0, 191, 255, 0.3), stop:1 rgba(0, 153, 255, 0.3))",
        "app_title_color": "#00bfff"
    },
    "Forest": {
        "main_bg": "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0d1f0d, stop:0.5 #1a3d1a, stop:1 #0f2a0f)",
        "sidebar_bg": "rgba(13, 31, 13, 0.95)",
        "sidebar_border": "rgba(50, 200, 50, 0.3)",
        "card_bg": "rgba(26, 61, 26, 0.7)",
        "card_border": "rgba(50, 200, 50, 0.4)",
        "card_hover_bg": "rgba(35, 80, 35, 0.8)",
        "card_hover_border": "rgba(70, 220, 70, 0.6)",
        "primary_color": "#32c832",
        "secondary_color": "#64ff64",
        "text_primary": "#ffffff",
        "text_secondary": "#a0ffa0",
        "text_muted": "#60a060",
        "accent_color": "#28a028",
        "progress_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #32c832, stop:0.5 #28a028, stop:1 #1e801e)",
        "list_selected": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(50, 200, 50, 0.3), stop:1 rgba(40, 160, 40, 0.3))",
        "app_title_color": "#32c832"
    },
    "Sunset": {
        "main_bg": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1a0a00, stop:0.5 #331400, stop:1 #260f00)",
        "sidebar_bg": "rgba(26, 10, 0, 0.95)",
        "sidebar_border": "rgba(255, 120, 0, 0.3)",
        "card_bg": "rgba(51, 20, 0, 0.7)",
        "card_border": "rgba(255, 120, 0, 0.4)",
        "card_hover_bg": "rgba(70, 30, 0, 0.8)",
        "card_hover_border": "rgba(255, 140, 0, 0.6)",
        "primary_color": "#ff7800",
        "secondary_color": "#ffaa00",
        "text_primary": "#ffffff",
        "text_secondary": "#ffc080",
        "text_muted": "#c08040",
        "accent_color": "#ff5500",
        "progress_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ff7800, stop:0.5 #ff5500, stop:1 #cc4400)",
        "list_selected": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 120, 0, 0.3), stop:1 rgba(255, 85, 0, 0.3))",
        "app_title_color": "#ff7800"
    },
    "Midnight": {
        "main_bg": "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0a0e14, stop:1 #0f1419)",
        "sidebar_bg": "rgba(19, 24, 32, 0.95)",
        "sidebar_border": "rgba(37, 45, 64, 0.8)",
        "card_bg": "rgba(26, 31, 46, 0.6)",
        "card_border": "rgba(37, 45, 64, 0.8)",
        "card_hover_bg": "rgba(30, 35, 50, 0.7)",
        "card_hover_border": "rgba(0, 212, 255, 0.4)",
        "primary_color": "#00d4ff",
        "secondary_color": "#66bb6a",
        "text_primary": "#ffffff",
        "text_secondary": "#c5cdd9",
        "text_muted": "#8a93a8",
        "accent_color": "#0099cc",
        "progress_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00d4ff, stop:0.5 #00a8d8, stop:1 #0080b0)",
        "list_selected": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(0, 212, 255, 0.2), stop:1 rgba(0, 153, 204, 0.2))",
        "app_title_color": "#00d4ff"
    },
    "Royal Purple": {
        "main_bg": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1a0033, stop:0.5 #2d0052, stop:1 #1f003d)",
        "sidebar_bg": "rgba(26, 0, 51, 0.95)",
        "sidebar_border": "rgba(138, 43, 226, 0.3)",
        "card_bg": "rgba(45, 0, 82, 0.7)",
        "card_border": "rgba(138, 43, 226, 0.4)",
        "card_hover_bg": "rgba(60, 0, 110, 0.8)",
        "card_hover_border": "rgba(160, 60, 255, 0.6)",
        "primary_color": "#8a2be2",
        "secondary_color": "#da70d6",
        "text_primary": "#ffffff",
        "text_secondary": "#d8b5ff",
        "text_muted": "#9070b0",
        "accent_color": "#6a1bb2",
        "progress_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8a2be2, stop:0.5 #6a1bb2, stop:1 #4a0b82)",
        "list_selected": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(138, 43, 226, 0.3), stop:1 rgba(106, 27, 178, 0.3))",
        "app_title_color": "#8a2be2"
    }
}

def generate_stylesheet(theme_name):
    """Generate stylesheet based on theme"""
    theme = THEMES.get(theme_name, THEMES["Midnight"])
    
    return f"""
QMainWindow {{
    background: {theme['main_bg']};
}}

QListWidget {{
    background-color: {theme['sidebar_bg']};
    border: none;
    font-size: 13px;
    padding: 6px;
    outline: 0;
    border-radius: 8px;
}}

QListWidget::item {{
    color: {theme['text_secondary']};
    padding: 12px 14px;
    border-radius: 6px;
    margin: 2px 3px;
    border-left: 3px solid transparent;
}}

QListWidget::item:hover {{
    background-color: {theme['card_hover_bg']};
    border-left: 3px solid {theme['primary_color']};
    color: {theme['text_primary']};
}}

QListWidget::item:selected {{
    background: {theme['list_selected']};
    color: {theme['primary_color']};
    font-weight: 600;
    border-left: 3px solid {theme['primary_color']};
}}

QLabel#panel-title {{
    color: {theme['text_primary']};
    font-size: 26px;
    font-weight: 700;
    padding: 12px 0px;
    letter-spacing: 0.5px;
}}

QLabel#section-title {{
    color: {theme['primary_color']};
    font-size: 13px;
    font-weight: 600;
    padding: 8px 0px;
    text-transform: uppercase;
    letter-spacing: 1.2px;
}}

QLabel#info-key {{
    color: {theme['text_muted']};
    font-size: 13px;
    font-weight: 500;
}}

QLabel#info-value {{
    color: {theme['primary_color']};
    font-size: 13px;
    font-weight: 600;
}}

QLabel#info-value-secondary {{
    color: {theme['accent_color']};
    font-size: 13px;
    font-weight: 600;
}}

QFrame#separator {{
    background-color: {theme['card_border']};
    margin: 6px 0px;
}}

QProgressBar {{
    background-color: {theme['card_bg']};
    border: 1px solid {theme['card_border']};
    border-radius: 5px;
    height: 22px;
    text-align: center;
    color: white;
    font-weight: 600;
    font-size: 11px;
}}

QProgressBar::chunk {{
    background: {theme['progress_gradient']};
    border-radius: 3px;
}}

QPushButton {{
    background-color: {theme['card_bg']};
    color: {theme['primary_color']};
    border: 1px solid {theme['card_border']};
    border-radius: 5px;
    padding: 8px 14px;
    font-weight: 600;
    font-size: 12px;
}}

QPushButton:hover {{
    background-color: {theme['primary_color']};
    color: {theme['main_bg']};
    border: 1px solid {theme['primary_color']};
}}

QPushButton:pressed {{
    background-color: {theme['accent_color']};
}}

QPushButton:disabled {{
    background-color: {theme['card_bg']};
    color: {theme['text_muted']};
    border: 1px solid {theme['card_border']};
}}

QLineEdit {{
    background-color: {theme['card_bg']};
    color: {theme['text_secondary']};
    border: 1px solid {theme['card_border']};
    border-radius: 5px;
    padding: 8px 12px;
    font-size: 13px;
}}

QLineEdit:focus {{
    border: 1px solid {theme['primary_color']};
    background-color: {theme['card_hover_bg']};
}}

QComboBox {{
    background-color: {theme['card_bg']};
    color: {theme['text_secondary']};
    border: 1px solid {theme['card_border']};
    border-radius: 5px;
    padding: 6px 12px;
    font-size: 12px;
    min-width: 120px;
}}

QComboBox:hover {{
    border: 1px solid {theme['primary_color']};
}}

QComboBox::drop-down {{
    border: none;
    padding-right: 8px;
}}

QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid {theme['primary_color']};
    margin-right: 6px;
}}

QComboBox QAbstractItemView {{
    background-color: {theme['card_bg']};
    color: {theme['text_secondary']};
    border: 1px solid {theme['card_border']};
    selection-background-color: {theme['card_hover_bg']};
    selection-color: {theme['primary_color']};
    outline: 0;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollBar:vertical {{
    background-color: {theme['card_bg']};
    width: 10px;
    border-radius: 5px;
}}

QScrollBar::handle:vertical {{
    background-color: {theme['card_border']};
    border-radius: 5px;
    min-height: 20px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {theme['primary_color']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""

# ============= UI COMPONENTS =============

class InfoCard(QWidget):
    """Modern card for displaying hardware info"""
    def __init__(self, key, value, is_warning=False, theme_name="Midnight"):
        super().__init__()
        self.theme = THEMES.get(theme_name, THEMES["Midnight"])
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)
        
        key_label = QLabel(key)
        key_label.setObjectName("info-key")
        key_label.setMinimumWidth(140)
        
        value_label = QLabel(str(value))
        value_obj_name = "info-value-secondary" if is_warning else "info-value"
        value_label.setObjectName(value_obj_name)
        value_label.setWordWrap(True)
        value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        
        layout.addWidget(key_label)
        layout.addWidget(value_label, 1)
        
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.theme['card_bg']};
                border-radius: 6px;
                border: 1px solid {self.theme['card_border']};
            }}
            QWidget:hover {{
                border: 1px solid {self.theme['card_hover_border']};
                background-color: {self.theme['card_hover_bg']};
            }}
        """)

class ProgressCard(QWidget):
    """Card with progress bar for metrics"""
    def __init__(self, key, value, max_value, unit="", format_as_bytes=False, theme_name="Midnight"):
        super().__init__()
        self.theme = THEMES.get(theme_name, THEMES["Midnight"])
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(8)
        
        # Header
        header_layout = QHBoxLayout()
        key_label = QLabel(key)
        key_label.setObjectName("info-key")
        
        if format_as_bytes:
            value_text = fmt_bytes(value)
        else:
            value_text = f"{value:.1f} {unit}" if isinstance(value, float) else f"{value} {unit}"
        
        value_label = QLabel(value_text)
        value_label.setObjectName("info-value")
        header_layout.addWidget(key_label)
        header_layout.addStretch()
        header_layout.addWidget(value_label)
        main_layout.addLayout(header_layout)
        
        # Progress bar
        if max_value > 0:
            percentage = min(100, int((value / max_value) * 100))
            prog_bar = QProgressBar()
            prog_bar.setValue(percentage)
            prog_bar.setFormat(f"{percentage}%")
            main_layout.addWidget(prog_bar)
        
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.theme['card_bg']};
                border-radius: 6px;
                border: 1px solid {self.theme['card_border']};
            }}
        """)

class LoadingWidget(QWidget):
    """Loading indicator widget"""
    def __init__(self, theme_name="Midnight"):
        super().__init__()
        self.theme = THEMES.get(theme_name, THEMES["Midnight"])
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        
        label = QLabel("Loading...")
        label.setStyleSheet(f"color: {self.theme['primary_color']}; font-size: 16px; font-weight: 600;")
        label.setAlignment(Qt.AlignCenter)
        
        progress = QProgressBar()
        progress.setRange(0, 0)  # Indeterminate
        progress.setMaximumWidth(300)
        
        layout.addWidget(label)
        layout.addWidget(progress)

class DataLoader(QThread):
    """Background thread for loading panel data"""
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    
    def __init__(self, load_func):
        super().__init__()
        self.load_func = load_func
    
    def run(self):
        try:
            data = self.load_func()
            self.finished.emit(data)
        except Exception as e:
            self.error.emit(str(e))

class InfoPanel(QWidget):
    """Main information panel with lazy loading"""
    def __init__(self, title, icon_name, theme_name="Midnight"):
        super().__init__()
        self.loaded = False
        self.title = title
        self.icon_name = icon_name
        self.theme_name = theme_name
        self.theme = THEMES.get(theme_name, THEMES["Midnight"])
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 16, 24, 16)
        main_layout.setSpacing(12)
        main_layout.setAlignment(Qt.AlignTop)
        
        # Title with icon
        title_layout = QHBoxLayout()
        if QTA_AVAILABLE and icon_name:
            try:
                icon = qta.IconWidget(icon_name, color=self.theme['primary_color'])
                icon.setIconSize(QSize(28, 28))
                title_layout.addWidget(icon)
            except:
                pass
        
        title_label = QLabel(title)
        title_label.setObjectName("panel-title")
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        
        # Copy button
        self.copy_btn = QPushButton("📋 Copy")
        self.copy_btn.setMaximumWidth(100)
        self.copy_btn.clicked.connect(self.copy_to_clipboard)
        title_layout.addWidget(self.copy_btn)
        
        main_layout.addLayout(title_layout)
        
        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFixedHeight(1)
        sep.setObjectName("separator")
        main_layout.addWidget(sep)
        
        # Content area with scroll
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("border: none; background-color: transparent;")
        
        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background-color: transparent;")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setSpacing(8)
        self.content_layout.setAlignment(Qt.AlignTop)
        
        # Loading widget
        self.loading_widget = LoadingWidget(theme_name)
        self.content_layout.addWidget(self.loading_widget)
        
        self.scroll.setWidget(self.content_widget)
        main_layout.addWidget(self.scroll)
        
        self.copy_data = {}
        self.populate_func = None
    
    def set_populate_func(self, func):
        """Set the function to populate this panel"""
        self.populate_func = func
    
    def load_data(self):
        """Load panel data (called when panel becomes visible)"""
        if self.loaded or not self.populate_func:
            return
        
        self.loaded = True
        self.loading_widget.hide()
        
        try:
            self.populate_func(self)
        except Exception as e:
            error_label = QLabel(f"Error loading data: {str(e)}")
            error_label.setStyleSheet(f"color: {self.theme['accent_color']}; padding: 20px;")
            error_label.setWordWrap(True)
            self.content_layout.addWidget(error_label)

    def add_info(self, key, value, is_warning=False):
        """Add an info card"""
        card = InfoCard(key, value, is_warning, self.theme_name)
        self.content_layout.addWidget(card)
        self.copy_data[key] = value

    def add_progress(self, key, value, max_value, unit="", format_as_bytes=False):
        """Add a progress card"""
        card = ProgressCard(key, value, max_value, unit, format_as_bytes, self.theme_name)
        self.content_layout.addWidget(card)
        if format_as_bytes:
            self.copy_data[key] = fmt_bytes(value)
        else:
            self.copy_data[key] = f"{value} {unit}"

    def add_section_title(self, title):
        """Add a section title"""
        label = QLabel(title)
        label.setObjectName("section-title")
        self.content_layout.addWidget(label)

    def add_separator(self):
        """Add a separator line"""
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFixedHeight(1)
        line.setObjectName("separator")
        self.content_layout.addWidget(line)

    def copy_to_clipboard(self):
        """Copy panel data to clipboard"""
        try:
            text = f"=== {self.title} ===\n\n"
            text += "\n".join([f"{k}: {v}" for k, v in self.copy_data.items()])
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            
            # Visual feedback
            original_text = self.copy_btn.text()
            self.copy_btn.setText("✓ Copied!")
            self.copy_btn.setEnabled(False)
            QTimer.singleShot(1500, lambda: (
                self.copy_btn.setText(original_text),
                self.copy_btn.setEnabled(True)
            ))
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to copy: {str(e)}")

# ============= MAIN APPLICATION =============

class HardwareApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_theme = "Midnight"
        self.setWindowTitle("System Spec Viewer Pro")
        self.setGeometry(100, 100, 1280, 750)
        self.setStyleSheet(generate_stylesheet(self.current_theme))
        
        # Check WMI availability
        if not WMI_AVAILABLE:
            QMessageBox.warning(self, "Warning", 
                              "WMI module not available. Some features may be limited.\n"
                              "Install with: pip install wmi")
        
        # Main layout
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar
        sidebar_layout = QVBoxLayout()
        sidebar_layout.setContentsMargins(12, 12, 12, 12)
        sidebar_layout.setSpacing(12)
        
        # App title
        app_title = QLabel("System Info")
        app_title.setFont(QFont("Arial", 18, QFont.Bold))
        app_title.setStyleSheet(f"color: {THEMES[self.current_theme]['app_title_color']}; padding: 8px;")
        sidebar_layout.addWidget(app_title)
        
        # Theme selector
        theme_layout = QHBoxLayout()
        theme_label = QLabel("Theme:")
        theme_label.setStyleSheet(f"color: {THEMES[self.current_theme]['text_secondary']}; font-size: 12px;")
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(THEMES.keys()))
        self.theme_combo.setCurrentText(self.current_theme)
        self.theme_combo.currentTextChanged.connect(self.change_theme)
        theme_layout.addWidget(theme_label)
        theme_layout.addWidget(self.theme_combo, 1)
        sidebar_layout.addLayout(theme_layout)
        
        # Search bar
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Search panels...")
        self.search_bar.textChanged.connect(self.filter_panels)
        sidebar_layout.addWidget(self.search_bar)
        
        # Navigation list
        self.nav_list = QListWidget()
        self.nav_list.setFixedWidth(250)
        self.nav_list.setIconSize(QSize(18, 18))
        sidebar_layout.addWidget(self.nav_list)
        
        # Refresh button
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_current_panel)
        sidebar_layout.addWidget(refresh_btn)
        
        sidebar_layout.addStretch()
        
        self.sidebar_widget = QWidget()
        self.sidebar_widget.setLayout(sidebar_layout)
        self.sidebar_widget.setMaximumWidth(280)
        self.sidebar_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {THEMES[self.current_theme]['sidebar_bg']};
                border-right: 1px solid {THEMES[self.current_theme]['sidebar_border']};
            }}
        """)
        main_layout.addWidget(self.sidebar_widget)
        
        # Content area
        self.stacked_widget = QStackedWidget()
        main_layout.addWidget(self.stacked_widget)
        
        # Create panels
        self.panel_names = []
        self.panels = []
        
        self.create_panel("System", "fa5s.desktop", self.populate_system_panel)
        self.create_panel("CPU", "fa5s.microchip", self.populate_cpu_panel)
        self.create_panel("GPU", "fa5s.gamepad", self.populate_gpu_panel)
        self.create_panel("Memory", "fa5s.memory", self.populate_ram_panel)
        self.create_panel("Storage", "fa5s.hdd", self.populate_disk_panel)
        self.create_panel("Network", "fa5s.network-wired", self.populate_network_panel)
        
        self.nav_list.currentRowChanged.connect(self.switch_panel)
        self.nav_list.setCurrentRow(0)
        
        self.setCentralWidget(central_widget)
        
        # GPU refresh timer (only if GPU panel is visible)
        self.gpu_refresh_timer = QTimer()
        self.gpu_refresh_timer.timeout.connect(self.refresh_gpu_if_visible)
        self.gpu_refresh_timer.start(3000)  # Every 3 seconds
        
        # Load first panel
        QTimer.singleShot(100, lambda: self.panels[0].load_data())

    def change_theme(self, theme_name):
        """Change application theme"""
        self.current_theme = theme_name
        self.setStyleSheet(generate_stylesheet(theme_name))
        
        # Update sidebar
        self.sidebar_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {THEMES[theme_name]['sidebar_bg']};
                border-right: 1px solid {THEMES[theme_name]['sidebar_border']};
            }}
        """)
        
        # Reload all panels with new theme
        for panel in self.panels:
            panel.theme_name = theme_name
            panel.theme = THEMES[theme_name]
            if panel.loaded:
                # Clear and reload
                for i in reversed(range(panel.content_layout.count())):
                    widget = panel.content_layout.itemAt(i).widget()
                    if widget:
                        widget.deleteLater()
                
                panel.copy_data.clear()
                panel.loaded = False
                panel.loading_widget = LoadingWidget(theme_name)
                panel.content_layout.addWidget(panel.loading_widget)
                QTimer.singleShot(100, panel.load_data)

    def create_panel(self, name, icon, populate_func):
        """Create a new panel"""
        panel = InfoPanel(name, icon, self.current_theme)
        panel.set_populate_func(populate_func)
        self.panels.append(panel)
        self.stacked_widget.addWidget(panel)
        
        list_item = QListWidgetItem(name)
        if QTA_AVAILABLE and icon:
            try:
                list_item.setIcon(qta.icon(icon, color=THEMES[self.current_theme]['text_muted'], 
                                          color_active=THEMES[self.current_theme]['primary_color']))
            except:
                pass
        self.nav_list.addItem(list_item)
        self.panel_names.append(name)

    def switch_panel(self, index):
        """Switch to a different panel"""
        if index < 0 or index >= len(self.panels):
            return
        
        self.stacked_widget.setCurrentIndex(index)
        
        # Load panel data if not loaded
        current_panel = self.panels[index]
        if not current_panel.loaded:
            QTimer.singleShot(50, current_panel.load_data)

    def filter_panels(self, text):
        """Filter navigation items based on search"""
        text = text.lower()
        for i, name in enumerate(self.panel_names):
            self.nav_list.item(i).setHidden(text not in name.lower())

    def refresh_current_panel(self):
        """Refresh the currently visible panel"""
        current_index = self.stacked_widget.currentIndex()
        if current_index >= 0:
            panel = self.panels[current_index]
            
            # Clear existing content
            for i in reversed(range(panel.content_layout.count())):
                widget = panel.content_layout.itemAt(i).widget()
                if widget:
                    widget.deleteLater()
            
            panel.copy_data.clear()
            panel.loaded = False
            panel.loading_widget = LoadingWidget(self.current_theme)
            panel.content_layout.addWidget(panel.loading_widget)
            
            # Reload
            QTimer.singleShot(100, panel.load_data)

    def refresh_gpu_if_visible(self):
        """Refresh GPU panel if it's currently visible"""
        current_index = self.stacked_widget.currentIndex()
        if current_index == 2 and self.panels[2].loaded:  # GPU panel index
            self.refresh_current_panel()

    def closeEvent(self, event):
        """Clean up on close"""
        self.gpu_refresh_timer.stop()
        event.accept()

    # ============= PANEL POPULATION FUNCTIONS =============

    def populate_system_panel(self, panel):
        """Populate system information panel"""
        panel.add_section_title("Operating System")
        panel.add_info("OS:", f"{platform.system()} {platform.release()}")
        panel.add_info("Version:", platform.version())
        panel.add_info("Architecture:", platform.machine())
        panel.add_info("Hostname:", platform.node())
        
        try:
            boot_time = psutil.boot_time()
            from datetime import datetime
            boot_datetime = datetime.fromtimestamp(boot_time)
            panel.add_info("Boot Time:", boot_datetime.strftime("%Y-%m-%d %H:%M:%S"))
        except:
            pass
        
        if not WMI_AVAILABLE:
            return
        
        try:
            c = get_wmi_instance()
            if not c:
                return
            
            # Motherboard
            boards = list(c.Win32_BaseBoard())
            if boards:
                board = boards[0]
                panel.add_separator()
                panel.add_section_title("Motherboard")
                panel.add_info("Manufacturer:", board.Manufacturer or "N/A")
                panel.add_info("Model:", board.Product or "N/A")
                panel.add_info("Serial Number:", board.SerialNumber or "N/A")
            
            # BIOS
            bios_list = list(c.Win32_BIOS())
            if bios_list:
                bios = bios_list[0]
                panel.add_separator()
                panel.add_section_title("BIOS")
                panel.add_info("Version:", bios.SMBIOSBIOSVersion or "N/A")
                panel.add_info("Manufacturer:", bios.Manufacturer or "N/A")
                panel.add_info("Release Date:", bios.ReleaseDate[:8] if bios.ReleaseDate else "N/A")
        except Exception as e:
            print(f"Error loading system info: {e}")

    def populate_cpu_panel(self, panel):
        """Populate CPU information panel"""
        panel.add_section_title("Processor Information")
        
        # Basic info from platform
        panel.add_info("Processor:", platform.processor() or "Unknown")
        
        # psutil CPU info
        try:
            cpu_freq = psutil.cpu_freq()
            if cpu_freq:
                panel.add_info("Current Frequency:", f"{cpu_freq.current:.0f} MHz")
                panel.add_info("Max Frequency:", f"{cpu_freq.max:.0f} MHz")
            
            panel.add_info("Physical Cores:", str(psutil.cpu_count(logical=False)))
            panel.add_info("Logical Cores:", str(psutil.cpu_count(logical=True)))
            
            cpu_percent = psutil.cpu_percent(interval=0.1)
            panel.add_progress("CPU Usage", cpu_percent, 100, "%")
        except Exception as e:
            print(f"Error loading CPU info: {e}")
        
        if not WMI_AVAILABLE:
            return
        
        try:
            c = get_wmi_instance()
            if not c:
                return
            
            cpus = list(c.Win32_Processor())
            if cpus:
                cpu = cpus[0]
                panel.add_separator()
                panel.add_section_title("Detailed Information")
                panel.add_info("Name:", cpu.Name or "N/A")
                panel.add_info("Manufacturer:", cpu.Manufacturer or "N/A")
                panel.add_info("Socket:", cpu.SocketDesignation or "N/A")
                
                if cpu.L2CacheSize:
                    panel.add_info("L2 Cache:", f"{cpu.L2CacheSize} KB")
                if cpu.L3CacheSize:
                    panel.add_info("L3 Cache:", f"{cpu.L3CacheSize} KB")
        except Exception as e:
            print(f"Error loading detailed CPU info: {e}")

    def populate_gpu_panel(self, panel):
        """Populate GPU information panel"""
        gpus = detect_gpus()
        
        for idx, g in enumerate(gpus):
            if idx > 0:
                panel.add_separator()
            
            panel.add_section_title(f"GPU Device {idx + 1}")
            panel.add_info("Name:", g.get('name', 'N/A'))
            
            vendor = vendor_from_pnp(g.get("pnp"))
            if vendor:
                panel.add_info("Vendor:", vendor)
            
            driver = g.get('driver', 'N/A')
            panel.add_info("Driver Version:", driver)
            
            vram_total = g.get("vram_total")
            if vram_total:
                panel.add_info("VRAM Total:", fmt_bytes(vram_total))
            
            vram_used = g.get("vram_used")
            if vram_used is not None and vram_total:
                panel.add_progress("VRAM Usage", vram_used, vram_total, format_as_bytes=True)
            
            util_pct = g.get("util_pct")
            if util_pct is not None:
                panel.add_progress("GPU Load", util_pct, 100, "%")
            
            temp_c = g.get("temp_c")
            if temp_c is not None:
                is_hot = temp_c > 80
                panel.add_info("Temperature:", f"{temp_c} °C", is_warning=is_hot)
            
            panel.add_info("Detection Method:", g.get('source', 'unknown'))

    def populate_ram_panel(self, panel):
        """Populate RAM information panel"""
        try:
            mem = psutil.virtual_memory()
            
            panel.add_section_title("Memory Summary")
            panel.add_progress("RAM Usage", mem.used, mem.total, format_as_bytes=True)
            panel.add_info("Total RAM:", fmt_bytes(mem.total))
            panel.add_info("Available RAM:", fmt_bytes(mem.available))
            panel.add_info("Used RAM:", fmt_bytes(mem.used))
            panel.add_info("Usage Percentage:", f"{mem.percent}%")
            
            # Swap memory
            swap = psutil.swap_memory()
            if swap.total > 0:
                panel.add_separator()
                panel.add_section_title("Swap Memory")
                panel.add_progress("Swap Usage", swap.used, swap.total, format_as_bytes=True)
                panel.add_info("Total Swap:", fmt_bytes(swap.total))
                panel.add_info("Used Swap:", fmt_bytes(swap.used))
        except Exception as e:
            print(f"Error loading RAM info: {e}")
        
        if not WMI_AVAILABLE:
            return
        
        try:
            c = get_wmi_instance()
            if not c:
                return
            
            modules = list(c.Win32_PhysicalMemory())
            if modules:
                panel.add_separator()
                panel.add_section_title("Physical Memory Modules")
                panel.add_info("Memory Slots:", str(len(modules)))
                
                for i, mem_module in enumerate(modules):
                    if i > 0:
                        panel.add_separator()
                    
                    try:
                        cap_gb = int(mem_module.Capacity) / (1024**3)
                        panel.add_info(f"Module {i+1} Capacity:", f"{cap_gb:.2f} GB")
                        
                        if mem_module.Speed:
                            panel.add_info(f"Module {i+1} Speed:", f"{mem_module.Speed} MHz")
                        
                        if mem_module.Manufacturer:
                            panel.add_info(f"Module {i+1} Manufacturer:", 
                                         mem_module.Manufacturer.strip())
                        
                        if mem_module.PartNumber:
                            panel.add_info(f"Module {i+1} Part Number:", 
                                         mem_module.PartNumber.strip())
                    except Exception as e:
                        print(f"Error reading memory module {i}: {e}")
        except Exception as e:
            print(f"Error loading physical memory info: {e}")

    def populate_disk_panel(self, panel):
        """Populate storage information panel"""
        try:
            partitions = psutil.disk_partitions()
            
            panel.add_section_title("Disk Partitions")
            
            for idx, partition in enumerate(partitions):
                if idx > 0:
                    panel.add_separator()
                
                panel.add_info(f"Device:", partition.device)
                panel.add_info(f"Mount Point:", partition.mountpoint)
                panel.add_info(f"File System:", partition.fstype)
                
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    panel.add_progress(f"Usage", usage.used, usage.total, format_as_bytes=True)
                    panel.add_info(f"Total Size:", fmt_bytes(usage.total))
                    panel.add_info(f"Free Space:", fmt_bytes(usage.free))
                except PermissionError:
                    panel.add_info(f"Status:", "Access Denied", is_warning=True)
                except Exception as e:
                    panel.add_info(f"Status:", f"Error: {str(e)}", is_warning=True)
        except Exception as e:
            print(f"Error loading disk info: {e}")
        
        if not WMI_AVAILABLE:
            return
        
        try:
            c = get_wmi_instance()
            if not c:
                return
            
            disks = list(c.Win32_DiskDrive())
            if disks:
                panel.add_separator()
                panel.add_section_title("Physical Drives")
                
                for idx, disk in enumerate(disks):
                    if idx > 0:
                        panel.add_separator()
                    
                    panel.add_info(f"Drive {idx+1} Model:", disk.Model or "N/A")
                    
                    if disk.Size:
                        size_gb = int(disk.Size) / (1024**3)
                        panel.add_info(f"Drive {idx+1} Size:", f"{size_gb:.2f} GB")
                    
                    if disk.SerialNumber:
                        panel.add_info(f"Drive {idx+1} Serial:", disk.SerialNumber.strip())
                    
                    panel.add_info(f"Drive {idx+1} Interface:", disk.InterfaceType or "N/A")
                    panel.add_info(f"Drive {idx+1} Partitions:", str(disk.Partitions))
        except Exception as e:
            print(f"Error loading physical drive info: {e}")

    def populate_network_panel(self, panel):
        """Populate network information panel"""
        try:
            # Network interfaces
            if_addrs = psutil.net_if_addrs()
            if_stats = psutil.net_if_stats()
            
            panel.add_section_title("Network Interfaces")
            
            for idx, (interface_name, addrs) in enumerate(if_addrs.items()):
                if idx > 0:
                    panel.add_separator()
                
                panel.add_info("Interface:", interface_name)
                
                # Status
                if interface_name in if_stats:
                    stats = if_stats[interface_name]
                    status = "Up" if stats.isup else "Down"
                    panel.add_info("Status:", status, is_warning=(not stats.isup))
                    panel.add_info("Speed:", f"{stats.speed} Mbps" if stats.speed > 0 else "N/A")
                
                # Addresses
                for addr in addrs:
                    if addr.family == 2:  # IPv4
                        panel.add_info("IPv4 Address:", addr.address)
                        if addr.netmask:
                            panel.add_info("Netmask:", addr.netmask)
                    elif addr.family == 23:  # IPv6
                        panel.add_info("IPv6 Address:", addr.address)
                    elif addr.family == -1:  # MAC
                        panel.add_info("MAC Address:", addr.address)
            
            # Network I/O statistics
            net_io = psutil.net_io_counters()
            panel.add_separator()
            panel.add_section_title("Network Statistics")
            panel.add_info("Bytes Sent:", fmt_bytes(net_io.bytes_sent))
            panel.add_info("Bytes Received:", fmt_bytes(net_io.bytes_recv))
            panel.add_info("Packets Sent:", str(net_io.packets_sent))
            panel.add_info("Packets Received:", str(net_io.packets_recv))
            
        except Exception as e:
            print(f"Error loading network info: {e}")

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("System Spec Viewer Pro")
    
    # Set application font
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    
    window = HardwareApp()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()