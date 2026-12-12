"""
Police Academy Visitor Management System.

A Flask web form (opened by scanning a QR code) lets visitors check in over the
local network; a PyQt6 desktop window lets staff start/stop the server, print
the QR code, search the records and export them to Excel. Runs fully offline.
"""
import socket
import sys
import threading

import qrcode
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from PIL.ImageQt import ImageQt
from PyQt6 import QtCore, QtGui, QtWidgets
from werkzeug.serving import make_server

from database import COLUMNS, export_visitors_to_excel, init_db, insert_visitor, query_visitors

DEFAULT_PORT = 5000


# ----------------------------------------------------------------------------
# Web form (Flask)
# ----------------------------------------------------------------------------
app = Flask(__name__)


@app.route("/")
def index():
    return redirect(url_for("visit"))


@app.route("/visit")
def visit():
    return render_template("visit.html")


@app.route("/submit", methods=["POST"])
def submit():
    name = request.form.get("name", "").strip()
    national_id = request.form.get("national_id", "").strip()
    phone = request.form.get("phone", "").strip()
    reason = request.form.get("reason", "").strip()

    if not name or not national_id or not phone:
        return "Missing required fields", 400
    if not (national_id.isdigit() and len(national_id) == 14):
        return "الرقم القومي يجب أن يكون 14 رقم", 400
    if not (phone.isdigit() and len(phone) == 11):
        return "رقم التليفون يجب أن يكون 11 رقم", 400

    insert_visitor(name, national_id, phone, reason)
    return render_template("thank_you.html")


@app.route("/api/visitors")
def api_visitors():
    # Visitor data (national IDs, phones) is private: only the admin PC itself
    # may read it. Visitors' phones on the network get 403 Forbidden.
    if request.remote_addr not in ("127.0.0.1", "::1"):
        abort(403)
    return jsonify([dict(zip(COLUMNS, row)) for row in query_visitors()])


# ----------------------------------------------------------------------------
# Server control (a real start/stop, not just a flag)
# ----------------------------------------------------------------------------
class ServerThread(threading.Thread):
    def __init__(self, host, port):
        super().__init__(daemon=True)
        self.server = make_server(host, port, app, threaded=True)  # raises OSError if the port is busy

    def run(self):
        self.server.serve_forever()

    def shutdown(self):
        self.server.shutdown()
        self.server.server_close()


def get_local_ip():
    """IP of this PC on the local network (no data is actually sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.100", 5000))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ----------------------------------------------------------------------------
# Admin window (PyQt6)
# ----------------------------------------------------------------------------
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Police Academy Visitor Manager")
        self.resize(900, 600)
        self.server = None
        self.current_qr_img = None

        central_widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(central_widget)
        self.setCentralWidget(central_widget)

        # server controls
        top_row = QtWidgets.QHBoxLayout()
        self.ip_value = QtWidgets.QLineEdit(get_local_ip())
        self.port_value = QtWidgets.QLineEdit(str(DEFAULT_PORT))
        self.start_btn = QtWidgets.QPushButton("Start Server")
        self.stop_btn = QtWidgets.QPushButton("Stop Server")
        self.stop_btn.setEnabled(False)
        self.start_btn.setStyleSheet("background-color: #28a745; color: white; font-weight: bold;")
        self.stop_btn.setStyleSheet("background-color: #dc3545; color: white; font-weight: bold;")
        top_row.addWidget(QtWidgets.QLabel("Host IP:"))
        top_row.addWidget(self.ip_value)
        top_row.addWidget(QtWidgets.QLabel("Port:"))
        top_row.addWidget(self.port_value)
        top_row.addWidget(self.start_btn)
        top_row.addWidget(self.stop_btn)
        layout.addLayout(top_row)

        # QR code
        qr_row = QtWidgets.QHBoxLayout()
        self.qr_label = QtWidgets.QLabel()
        self.qr_label.setFixedSize(200, 200)
        qr_controls = QtWidgets.QVBoxLayout()
        self.generate_qr_btn = QtWidgets.QPushButton("Generate QR for /visit")
        self.qr_url_label = QtWidgets.QLineEdit()
        self.qr_url_label.setReadOnly(True)
        self.save_qr_btn = QtWidgets.QPushButton("Save QR image")
        qr_controls.addWidget(self.generate_qr_btn)
        qr_controls.addWidget(self.qr_url_label)
        qr_controls.addWidget(self.save_qr_btn)
        qr_row.addWidget(self.qr_label)
        qr_row.addLayout(qr_controls)
        layout.addLayout(qr_row)

        # search / export
        search_row = QtWidgets.QHBoxLayout()
        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setPlaceholderText("Search by name, national ID or phone...")
        self.search_btn = QtWidgets.QPushButton("Search")
        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        self.export_btn = QtWidgets.QPushButton("Export Excel")
        search_row.addWidget(self.search_input)
        search_row.addWidget(self.search_btn)
        search_row.addWidget(self.refresh_btn)
        search_row.addWidget(self.export_btn)
        layout.addLayout(search_row)

        self.table = QtWidgets.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "National ID", "Phone", "Reason", "Submitted At"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        self.start_btn.clicked.connect(self.on_start)
        self.stop_btn.clicked.connect(self.on_stop)
        self.generate_qr_btn.clicked.connect(self.on_generate_qr)
        self.save_qr_btn.clicked.connect(self.on_save_qr)
        self.refresh_btn.clicked.connect(lambda: self.load_table())
        self.search_btn.clicked.connect(self.on_search)
        self.search_input.returnPressed.connect(self.on_search)
        self.export_btn.clicked.connect(self.on_export)

        self.load_table()
        self.statusBar().showMessage("جاهز للعمل ✅")

    # --- helpers -------------------------------------------------------------
    def _host_port(self):
        host = self.ip_value.text().strip() or "0.0.0.0"
        try:
            port = int(self.port_value.text().strip() or DEFAULT_PORT)
        except ValueError:
            QtWidgets.QMessageBox.warning(self, "Port", "Port must be a number, e.g. 5000.")
            return None, None
        return host, port

    # --- server --------------------------------------------------------------
    def on_start(self):
        host, port = self._host_port()
        if port is None:
            return
        try:
            self.server = ServerThread(host, port)
        except OSError as e:
            QtWidgets.QMessageBox.critical(self, "Server", f"Could not start on {host}:{port}\n{e}")
            return
        self.server.start()
        QtWidgets.QMessageBox.information(self, "Server", f"Server started on http://{host}:{port} ✅")
        self.statusBar().showMessage(f"السيرفر شغال على {host}:{port}")
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.ip_value.setEnabled(False)
        self.port_value.setEnabled(False)

    def on_stop(self):
        if self.server:
            self.server.shutdown()
            self.server = None
        QtWidgets.QMessageBox.warning(self, "Server", "Server stopped ⛔")
        self.statusBar().showMessage("Server is turned off ❌")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.ip_value.setEnabled(True)
        self.port_value.setEnabled(True)

    def closeEvent(self, event):
        if self.server:
            self.server.shutdown()
        super().closeEvent(event)

    # --- QR code -------------------------------------------------------------
    def on_generate_qr(self):
        host, port = self._host_port()
        if port is None:
            return
        if host in ("0.0.0.0", "127.0.0.1", "localhost"):
            host = get_local_ip()   # a phone cannot reach "localhost" of this PC
        url = f"http://{host}:{port}/visit"
        self.qr_url_label.setText(url)

        img = qrcode.make(url).get_image()
        pix = QtGui.QPixmap.fromImage(ImageQt(img).copy()).scaled(
            200, 200, QtCore.Qt.AspectRatioMode.KeepAspectRatio)
        self.qr_label.setPixmap(pix)
        self.current_qr_img = img

    def on_save_qr(self):
        if self.current_qr_img is None:
            QtWidgets.QMessageBox.warning(self, "QR", "Generate a QR first.")
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save QR", "visitor_qr.png", "PNG Files (*.png)")
        if path:
            self.current_qr_img.save(path)
            QtWidgets.QMessageBox.information(self, "Saved", f"QR saved to {path}")

    # --- table ---------------------------------------------------------------
    def load_table(self, search=None):
        rows = query_visitors(search)
        self.table.setRowCount(0)
        for r in rows:
            row_idx = self.table.rowCount()
            self.table.insertRow(row_idx)
            for c, val in enumerate(r):
                self.table.setItem(row_idx, c, QtWidgets.QTableWidgetItem("" if val is None else str(val)))
        self.statusBar().showMessage(f"{len(rows)} visitor(s)")

    def on_search(self):
        self.load_table(search=self.search_input.text().strip())

    def on_export(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export Excel", "visitors.xlsx", "Excel Files (*.xlsx)")
        if path:
            export_visitors_to_excel(path)
            QtWidgets.QMessageBox.information(self, "Export", f"Exported visitors to {path}")


def main():
    init_db()
    app_qt = QtWidgets.QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app_qt.exec())


if __name__ == "__main__":
    main()
