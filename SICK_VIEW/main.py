# main.py
import sys
import logging
import signal
import argparse
import json
import os
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QPushButton, QListWidget,
    QDockWidget, QToolBar, QWidget, QHBoxLayout,
    QLabel, QMessageBox, QLineEdit, QComboBox, QSizePolicy,
    QFileDialog
)
from config import CONFIG, LIDAR_SPECS
from network import SickScanThread, PlaybackThread
from ui_components import PointCloudView

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MainWindow(QMainWindow):
    def __init__(self, ip, lidar_type):
        super().__init__()
        self.setWindowTitle("SICK LiDAR Point Cloud Viewer")
        self.resize(1280, 900)

        self.view = PointCloudView(self)
        self.setCentralWidget(self.view)

        self.history = QListWidget()
        self.history.setMaximumHeight(200)
        self.history.setStyleSheet("background-color: #2d2d2d; color: #a0e0a0; font-family: Consolas; font-size: 10pt;")
        self.history.setAlternatingRowColors(True)

        self.status_label = QLabel("Initializing...")
        self.status_label.setStyleSheet("color: #aaa; padding: 4px;")
        self.statusBar().addPermanentWidget(self.status_label)

        # 录制相关状态
        self.is_recording = False
        self.recorded_data = {"frames": []}
        self.playback_thread = None

        self._create_toolbar(lidar_type)
        self._create_dock()

        self.view.distanceMeasured.connect(self._add_to_history)
        self.view.pointSelected.connect(self._update_status_bar)

        self.thread = None
        self._start_thread(ip, LIDAR_SPECS[lidar_type]["DEFAULT_PORT"], lidar_type)

    def _create_toolbar(self, lidar_type):
        toolbar = QToolBar("Controls")
        toolbar.setMovable(False)
        toolbar.setStyleSheet("QToolBar { background-color: #333; padding: 4px; spacing: 12px; } QPushButton { background-color: #4a5a6a; color: white; border-radius: 4px; padding: 6px 12px; font-weight: bold; } QPushButton:checked { background-color: #a04040; } QLineEdit, QComboBox { background-color: #222; color: #ddd; border: 1px solid #555; padding: 4px; } QLabel { color: #eee; font-weight: bold; }")
        self.addToolBar(toolbar)

        toolbar.addWidget(QLabel(" IP: "))
        self.ip_input = QLineEdit(CONFIG["DEFAULT_IP"])
        toolbar.addWidget(self.ip_input)
        
        toolbar.addWidget(QLabel(" Type: "))
        self.type_combo = QComboBox()
        # 优先显示准确型号
        model_list = ["LMS511-20100", "LMS141-15100", "LMS5XX", "LMS1XX"]
        self.type_combo.addItems(model_list)
        self.type_combo.setCurrentText(lidar_type if lidar_type in model_list else "LMS511-20100")
        self.type_combo.currentTextChanged.connect(self._on_type_changed)
        toolbar.addWidget(self.type_combo)

        toolbar.addWidget(QLabel(" Port: "))
        self.port_input = QLineEdit(str(LIDAR_SPECS[lidar_type]["DEFAULT_PORT"]))
        self.port_input.setMaximumWidth(60)
        toolbar.addWidget(self.port_input)

        btn_reconnect = QPushButton("🔄 Reconnect")
        btn_reconnect.clicked.connect(self._manual_reconnect)
        toolbar.addWidget(btn_reconnect)

        toolbar.addSeparator()
        
        # 录制与播放按钮
        self.btn_record = QPushButton("⏺ Record")
        self.btn_record.setCheckable(True)
        self.btn_record.clicked.connect(self._toggle_record)
        toolbar.addWidget(self.btn_record)

        btn_play = QPushButton("▶ Play File")
        btn_play.clicked.connect(self._start_playback)
        toolbar.addWidget(btn_play)

        toolbar.addSeparator()
        btn_zoom_in = QPushButton("🔍")
        btn_zoom_out = QPushButton("🔎")
        self.btn_freeze = QPushButton("⏸ Freeze")
        self.btn_freeze.setCheckable(True)
        btn_clear = QPushButton("🗑 Clear")

        btn_zoom_in.clicked.connect(lambda: self.view.scale(1.25, 1.25))
        btn_zoom_out.clicked.connect(lambda: self.view.scale(0.8, 0.8))
        self.btn_freeze.clicked.connect(self.toggle_freeze)
        btn_clear.clicked.connect(self._clear_history)

        toolbar.addWidget(btn_zoom_in)
        toolbar.addWidget(btn_zoom_out)
        toolbar.addWidget(self.btn_freeze)
        
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(spacer)
        toolbar.addWidget(btn_clear)

    def _on_type_changed(self, text):
        self.port_input.setText(str(LIDAR_SPECS[text]["DEFAULT_PORT"]))

    def _create_dock(self):
        dock = QDockWidget(f"📏 Distance History (Max {CONFIG['MAX_HISTORY']})", self)
        dock.setWidget(self.history)
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)

    def _start_thread(self, ip, port, lidar_type):
        if self.playback_thread: self.playback_thread.stop()
        if self.thread: self.thread.stop()
        self.thread = SickScanThread(ip, port, lidar_type)
        self.thread.pointsReady.connect(self._handle_points)
        self.thread.statusUpdated.connect(self._update_status_bar)
        self.thread.errorOccurred.connect(self._handle_error)
        self.thread.start()

    def _handle_points(self, points):
        self.view.update_points(points)
        if self.is_recording:
            self.recorded_data["frames"].append({
                "timestamp": datetime.now().isoformat(),
                "points": points
            })
            if len(self.recorded_data["frames"]) % 10 == 0:
                self.statusBar().showMessage(f"Recording... {len(self.recorded_data['frames'])} frames", 1000)

    def _toggle_record(self):
        if self.btn_record.isChecked():
            self.is_recording = True
            self.recorded_data = {"frames": [], "metadata": {"lidar_type": self.type_combo.currentText(), "date": datetime.now().isoformat()}}
            self.btn_record.setText("⏹ Stop Rec")
            self.statusBar().showMessage("Recording started...", 2000)
        else:
            self.is_recording = False
            self.btn_record.setText("⏺ Record")
            self._save_recorded_data()

    def _save_recorded_data(self):
        if not self.recorded_data["frames"]:
            return
        
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Point Cloud Data", f"scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", "JSON Files (*.json)")
        if file_path:
            try:
                with open(file_path, 'w') as f:
                    json.dump(self.recorded_data, f)
                QMessageBox.information(self, "Success", f"Recorded {len(self.recorded_data['frames'])} frames to {os.path.basename(file_path)}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save data: {e}")
        self.recorded_data = {"frames": []}

    def _start_playback(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Point Cloud Data", "", "JSON Files (*.json)")
        if not file_path:
            return

        if self.thread: self.thread.stop()
        if self.playback_thread: self.playback_thread.stop()

        self.playback_thread = PlaybackThread(file_path)
        self.playback_thread.pointsReady.connect(self.view.update_points)
        self.playback_thread.statusUpdated.connect(self._update_status_bar)
        self.playback_thread.finishedPlayback.connect(lambda: QMessageBox.information(self, "Finished", "Playback finished."))
        self.playback_thread.start()

    def _manual_reconnect(self):
        try:
            self._start_thread(self.ip_input.text().strip(), int(self.port_input.text()), self.type_combo.currentText())
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Invalid port number.")

    def _add_to_history(self, text):
        self.history.addItem(text)
        self.history.scrollToBottom()
        if self.history.count() > CONFIG["MAX_HISTORY"]: self.history.takeItem(0)

    def _clear_history(self):
        self.history.clear()
        self.statusBar().showMessage("History cleared", 2000)

    def _update_status_bar(self, msg):
        if isinstance(msg, str): self.status_label.setText(msg)
        elif isinstance(msg, tuple): self.statusBar().showMessage(f"Point P{msg[0]} selected: ({msg[1]:.3f}, {msg[2]:.3f}) m", 2000)

    def _handle_error(self, error_msg):
        self.status_label.setText(f"✗ Error: {error_msg}")
        self.statusBar().showMessage(f"Error: {error_msg}. Reconnecting...", 5000)
        QTimer.singleShot(CONFIG["RECONNECT_DELAY_MS"], self._manual_reconnect)

    def toggle_freeze(self):
        frozen = self.btn_freeze.isChecked()
        self.view.toggle_freeze(frozen)
        self.btn_freeze.setText("▶ Resume" if frozen else "⏸ Freeze")

    def closeEvent(self, event):
        if self.thread: self.thread.stop()
        if self.playback_thread: self.playback_thread.stop()
        event.accept()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda s, f: QApplication.quit())
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", default=CONFIG["DEFAULT_IP"])
    parser.add_argument("--type", default=CONFIG["DEFAULT_LIDAR_TYPE"], choices=LIDAR_SPECS.keys())
    args = parser.parse_args()

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(45, 45, 45))
    palette.setColor(QPalette.WindowText, Qt.white)
    palette.setColor(QPalette.Base, QColor(30, 30, 30))
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.Button, QColor(60, 60, 60))
    palette.setColor(QPalette.ButtonText, Qt.white)
    app.setPalette(palette)

    win = MainWindow(args.ip, args.type)
    win.show()
    sys.exit(app.exec())
