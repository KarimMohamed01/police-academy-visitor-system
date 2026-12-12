# Visitor Management System for Police Academy

An offline visitor check-in system built with Python (Flask + PyQt6). Visitors scan a QR code with their phone and fill in a short Arabic web form on the local network; their record is saved to a local SQLite database. Staff manage everything from a desktop window: start/stop the server, print the QR code, search visitors and export the records to Excel. No internet connection is needed.

<img width="672" height="470" alt="Admin desktop window" src="https://github.com/user-attachments/assets/8f8c10ca-860d-4c0e-aa01-94482ac9b904" />

## ✨ Features

- 📱 **QR check-in:** visitors scan a QR code and register from their own phone, no app to install
- 📝 **Validated Arabic form:** name (Arabic/English letters only), 14-digit national ID, 11-digit phone, checked in the browser *and* on the server
- 🖥️ **Admin desktop window (PyQt6):** start/stop the server, generate and save the QR code
- 🔍 **Search** by name, national ID or phone
- 📊 **Export to Excel** for reports (pandas + openpyxl)
- 🔒 **Private data stays on the admin PC:** the JSON API answers only the admin PC itself; other devices on the network get *403 Forbidden*
- 🌐 **Fully offline:** runs on a local network with no internet

## 🛠️ Tech Stack

| Part | Technology |
|---|---|
| Admin interface | PyQt6 |
| Visitor web form | Flask + Jinja2 templates |
| Database | SQLite |
| Utilities | qrcode, Pillow, pandas, openpyxl |

## 📂 Project Structure

```
main.py                 # entry point: Flask routes, server start/stop, PyQt6 admin window
database.py             # SQLite storage: create tables, insert, search, export to Excel
templates/visit.html    # visitor check-in form (Arabic, right-to-left)
templates/thank_you.html# confirmation page
requirements.txt        # pinned dependencies
academy_visitors.db     # created automatically on first run (never committed, see .gitignore)
```

## ⚙️ Installation

```bash
git clone https://github.com/KarimMohamed01/police-academy-visitor-system.git
cd police-academy-visitor-system
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## ▶️ Usage

1. Run the app: `python main.py`. The admin window opens.
2. Check the **Host IP** (filled in automatically with this PC's network IP) and click **Start Server**.
3. Click **Generate QR for /visit**, then **Save QR image** and print it at the entrance.
4. Visitors scan the QR code with a phone **on the same Wi-Fi / network** and fill in the form
   (or open `http://<Host IP>:5000/visit` in a browser).
5. In the admin window, click **Refresh** to see new visitors, **Search** to find one, and **Export Excel** for a report.
6. Click **Stop Server** to close check-in.

## 🔐 Privacy & security notes

- Visitor data (national IDs, phone numbers) is personal data. `academy_visitors.db` and exported Excel files are in `.gitignore` and must never be uploaded.
- The `/api/visitors` endpoint only answers requests from the admin PC (`127.0.0.1`).
- The server uses Flask's built-in server, which is fine for a small local network. For a larger deployment, put it behind a production server (e.g. waitress) and add staff log-in.

## 🗺️ Roadmap

- Staff management with roles & permissions (the `staff` table already exists)
- Staff log-in for the admin window
- Check-out time for each visit

## 💡 What I learned

Building this taught me how to run a web server and a desktop GUI in the same program, using a background thread that can be cleanly started and stopped. It also made me think about personal data: a visitor system must validate input on the server, not only in the browser, and must never expose national IDs to the network.

## 📜 License

[MIT](LICENSE) © 2025 Karim Mohamed
