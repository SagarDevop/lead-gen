"""Modern dark desktop stylesheet for PySide6."""

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0F172A;
    color: #E2E8F0;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}

#Sidebar {
    background-color: #111827;
    border-right: 1px solid #1E293B;
}

#AppTitle {
    color: #F8FAFC;
    font-size: 16px;
    font-weight: 700;
    padding: 6px 4px;
}

#AppSubtitle {
    color: #94A3B8;
    font-size: 11px;
    padding-bottom: 8px;
}

QPushButton#NavButton {
    text-align: left;
    padding: 10px 14px;
    border-radius: 8px;
    border: none;
    background-color: transparent;
    color: #CBD5E1;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #1E293B;
    color: #FFFFFF;
}

QPushButton#NavButton[active="true"] {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

#TopBar {
    background-color: #111827;
    border-bottom: 1px solid #1E293B;
}

#Card {
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 10px;
}

QLabel#SectionTitle {
    font-size: 18px;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel#CardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #F1F5F9;
}

QLabel#MutedText {
    color: #94A3B8;
    font-size: 12px;
}

QLabel#KpiValue {
    font-size: 24px;
    font-weight: 700;
    color: #60A5FA;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateTimeEdit {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 7px 10px;
    color: #F1F5F9;
    selection-background-color: #2563EB;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border: 1px solid #3B82F6;
}

QComboBox QAbstractItemView {
    background-color: #1E293B;
    color: #F1F5F9;
    selection-background-color: #2563EB;
    border: 1px solid #334155;
}

QPushButton {
    background-color: #334155;
    color: #F8FAFC;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #475569;
}

QPushButton:disabled {
    background-color: #1E293B;
    color: #64748B;
}

QPushButton#PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
}

QPushButton#PrimaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton#SuccessButton {
    background-color: #16A34A;
    color: #FFFFFF;
}

QPushButton#SuccessButton:hover {
    background-color: #15803D;
}

QPushButton#DangerButton {
    background-color: #DC2626;
    color: #FFFFFF;
}

QPushButton#DangerButton:hover {
    background-color: #B91C1C;
}

QPushButton#TagButton {
    background-color: #1E293B;
    border: 1px solid #3B82F6;
    color: #93C5FD;
    padding: 5px 10px;
    font-size: 12px;
}

QPushButton#TagButton:hover {
    background-color: #1D4ED8;
    color: #FFFFFF;
}

QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #162032;
    gridline-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 6px;
    color: #E2E8F0;
}

QTableWidget::item:selected {
    background-color: #1D4ED8;
    color: #FFFFFF;
}

QHeaderView::section {
    background-color: #1E293B;
    color: #CBD5E1;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #334155;
    font-weight: 600;
}

QListWidget {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px;
}

QListWidget::item {
    padding: 8px 10px;
    border-radius: 5px;
}

QListWidget::item:selected {
    background-color: #2563EB;
    color: #FFFFFF;
}

QProgressBar {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 6px;
    text-align: center;
    height: 20px;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 5px;
}
"""
