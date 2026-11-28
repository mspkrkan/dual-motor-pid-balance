"""Koyu tema renkleri ve stil sayfasi. macOS acik/karanlik ayarindan bagimsizdir."""
from PySide6.QtGui import QColor, QPalette

ZEMIN = "#0b0f14"
KART = "#12171e"
KENAR = "#232a33"
GIRDI = "#0d1117"
DUGME = "#1b222b"
YAZI = "#e6edf3"
SOLUK = "#8b949e"
SOLUK2 = "#5b6472"

MAVI = "#60a5fa"
MAVI_DUGME = "#3b82f6"
TURUNCU = "#fb923c"
YESIL = "#22c55e"
YESIL_ACIK = "#4ade80"
KIRMIZI = "#ef4444"
KIRMIZI_ACIK = "#f87171"
AMBER = "#fbbf24"
MOR = "#a78bfa"
CAMGOBEGI = "#2dd4bf"
PEMBE = "#f472b6"
SARI = "#facc15"

MONO = "Menlo"

QSS = f"""
QMainWindow, QWidget#govde {{ background: {ZEMIN}; }}
QWidget {{ color: {YAZI}; font-size: 13px; }}
QLabel {{ background: transparent; }}
QFrame#kart {{ background: {KART}; border: 1px solid {KENAR}; border-radius: 12px; }}
QFrame#ustbar {{ background: {ZEMIN}; border-bottom: 1px solid {KENAR}; }}
QLabel#kartBaslik {{ color: {SOLUK}; font-size: 12px; font-weight: 700; letter-spacing: 1px; }}
QLabel#soluk {{ color: {SOLUK}; font-size: 12px; }}
QLabel#mono {{ font-family: {MONO}; }}

QPushButton {{ background: {DUGME}; border: 1px solid {KENAR}; border-radius: 8px; padding: 8px 12px;
              color: {YAZI}; font-weight: 600; }}
QPushButton:hover {{ background: #252e3a; }}
QPushButton:pressed {{ background: #2d3846; }}
QPushButton:checked {{ background: #2a3442; border-color: #3b4757; }}
QPushButton:disabled {{ background: {KART}; color: #4b5563; border-color: #1c222a; }}
QPushButton#birincil {{ background: {MAVI_DUGME}; border: none; color: white; }}
QPushButton#birincil:hover {{ background: #2563eb; }}
QPushButton#birincil:disabled {{ background: #1e3a5f; color: #64748b; }}
QPushButton#kucuk {{ padding: 4px 10px; font-size: 12px; }}

QComboBox, QDoubleSpinBox, QSpinBox {{ background: {GIRDI}; border: 1px solid {KENAR}; border-radius: 8px;
              padding: 6px 10px; font-family: {MONO}; font-size: 14px; }}
QComboBox:disabled, QDoubleSpinBox:disabled {{ color: #4b5563; }}
QComboBox QAbstractItemView {{ background: {KART}; border: 1px solid {KENAR}; selection-background-color: #1f2a37; }}

QTabWidget::pane {{ border: none; background: transparent; }}
QTabBar::tab {{ background: transparent; color: {SOLUK}; padding: 10px 12px; border: none;
              border-bottom: 2px solid transparent; font-weight: 600; }}
QTabBar::tab:selected {{ color: {YAZI}; border-bottom: 2px solid {MAVI}; }}
QTabBar::tab:hover {{ color: {YAZI}; }}

QProgressBar {{ background: {GIRDI}; border: 1px solid {KENAR}; border-radius: 4px; height: 8px;
              text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {MAVI}; border-radius: 3px; }}
QTableWidget {{ background: {GIRDI}; border: 1px solid {KENAR}; border-radius: 8px; gridline-color: {KENAR};
              font-family: {MONO}; font-size: 12px; }}
QHeaderView::section {{ background: {KART}; color: {SOLUK}; border: none; border-bottom: 1px solid {KENAR};
              padding: 4px; font-size: 11px; }}
QCheckBox {{ spacing: 8px; }}
QPlainTextEdit {{ background: transparent; border: none; font-family: {MONO}; font-size: 12px; color: {SOLUK}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {KENAR}; border-radius: 4px; min-height: 20px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: {KART}; color: {YAZI}; border: 1px solid {KENAR}; }}
"""


def koyu_palet():
    pal = QPalette()
    renkler = {
        QPalette.Window: ZEMIN, QPalette.WindowText: YAZI, QPalette.Base: GIRDI, QPalette.AlternateBase: KART,
        QPalette.Text: YAZI, QPalette.Button: DUGME, QPalette.ButtonText: YAZI, QPalette.BrightText: "#ffffff",
        QPalette.Highlight: MAVI_DUGME, QPalette.HighlightedText: "#ffffff", QPalette.ToolTipBase: KART,
        QPalette.ToolTipText: YAZI, QPalette.PlaceholderText: SOLUK2, QPalette.Link: MAVI,
        QPalette.Light: "#2a323d", QPalette.Midlight: "#222a33", QPalette.Mid: KENAR, QPalette.Dark: "#080b0f",
        QPalette.Shadow: "#000000",
    }
    for rol, renk in renkler.items():
        pal.setColor(rol, QColor(renk))
    for rol in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, rol, QColor("#4b5563"))
    return pal
