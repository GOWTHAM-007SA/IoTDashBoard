<<<<<<< HEAD
# IoTDashBoard
Real-time IoT sensor monitoring dashboard with live graphs, SQLite database, and data export functionality built using Python Flask
=======
# 🌐 IoT Sensor Monitoring Dashboard

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://sqlite.org)
[![Chart.js](https://img.shields.io/badge/Chart.js-FF6384?style=flat-square&logo=chartdotjs&logoColor=white)](https://chartjs.org)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

> A full-stack web application for real-time IoT sensor monitoring — simulating temperature, humidity, light, and motion sensors with live graphs, threshold alerts, and data export capabilities.

---

## 📸 Features at a Glance

| Feature | Description |
|---|---|
| ⚡ **Real-Time Updates** | Sensor cards refresh every 5 seconds automatically |
| 📈 **Interactive Charts** | Three live Chart.js graphs with smooth animations |
| ⚠️ **Smart Alerts** | Visual + logged alerts when sensors cross thresholds |
| 📤 **Data Export** | CSV (Excel-compatible) and PDF report downloads |
| 🌙 **Realistic Simulation** | Day/night cycles using sine wave mathematical models |
| 📱 **Responsive Design** | Works on desktop, tablet, and mobile |
| 🗄️ **Persistent Storage** | All readings stored in SQLite database |
| 📊 **Statistics Page** | Min/max/average analysis with gauge visualizations |

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     IoT Dashboard                           │
│                                                             │
│  ┌─────────────────┐        ┌──────────────────────────┐   │
│  │ Sensor Simulator│        │     SQLite Database       │   │
│  │ sensor_simulator│───────▶│     iot_dashboard.db      │   │
│  │ .py             │ every  │                          │   │
│  │                 │  5s    │  • sensor_readings table │   │
│  │ 🌡️ Temperature  │        │  • alerts table           │   │
│  │ 💧 Humidity     │        └──────────┬───────────────┘   │
│  │ 💡 Light        │                   │                   │
│  │ 🏃 Motion       │                   │                   │
│  └─────────────────┘        ┌──────────▼───────────────┐   │
│                             │    Flask Backend           │   │
│                             │    main.py                │   │
│                             │                          │   │
│                             │  GET /api/current        │   │
│                             │  GET /api/history        │   │
│                             │  GET /api/stats          │   │
│                             │  GET /api/alerts         │   │
│                             │  GET /api/export/csv     │   │
│                             │  GET /api/export/pdf     │   │
│                             └──────────┬───────────────┘   │
│                                        │ JSON               │
│                             ┌──────────▼───────────────┐   │
│                             │    Browser Frontend       │   │
│                             │                          │   │
│                             │  • index.html (Dashboard)│   │
│                             │  • statistics.html       │   │
│                             │  • about.html            │   │
│                             │  • style.css (Dark UI)   │   │
│                             │  • dashboard.js (logic)  │   │
│                             │  • Chart.js (graphs)     │   │
│                             └──────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

**Data Flow:**
`Sensor Simulator` → generates values → `Flask Backend` → stores in `SQLite` → `REST API` → `JavaScript fetch()` → `Chart.js` renders graphs

---

## 🛠️ Technologies Used

| Layer | Technology | Purpose |
|---|---|---|
| **Backend** | Python 3.10+ | Core programming language |
| **Web Framework** | Flask 3.0 | HTTP server, routing, templates |
| **Database** | SQLite (via sqlite3) | Persistent data storage |
| **Frontend** | HTML5 + CSS3 | Page structure and styling |
| **JavaScript** | Vanilla JS (ES2017+) | Dynamic updates, fetch API |
| **Charts** | Chart.js 4.4 | Interactive data visualization |
| **PDF Export** | ReportLab | Professional PDF generation |
| **CORS** | Flask-CORS | Cross-origin request handling |

---

## 📁 Project Structure

```
IoT Dashboard/
│
├── main.py                  # 🚀 Flask application & API endpoints
├── database.py              # 🗄️ Database layer (all SQLite operations)
├── sensor_simulator.py      # 📡 Realistic sensor data generation
├── requirements.txt         # 📦 Python package dependencies
├── README.md                # 📖 This file
├── .gitignore               # 🔒 Files to exclude from Git
│
├── templates/               # HTML templates (rendered by Flask/Jinja2)
│   ├── index.html           # Main dashboard page
│   ├── statistics.html      # Detailed statistics page
│   └── about.html           # Project information page
│
└── static/                  # Static files (served directly by Flask)
    ├── css/
    │   └── style.css        # Dark theme dashboard styling
    └── js/
        └── dashboard.js     # Frontend logic, Chart.js, fetch API
```

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.10+** — [Download here](https://python.org/downloads)
- **pip** — comes with Python
- **Git** (optional) — [Download here](https://git-scm.com)

### Installation

**Step 1: Navigate to the project folder**
```bash
cd path/to/IoT\ Dashboard
```

**Step 2: Create and activate a virtual environment**
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Mac / Linux
python3 -m venv venv
source venv/bin/activate
```

> 💡 A virtual environment is like a "clean room" for your Python packages.
> It prevents conflicts between different projects on your computer.

**Step 3: Install dependencies**
```bash
pip install -r requirements.txt
```

**Step 4: Run the application**
```bash
python main.py
```

**Step 5: Open your browser**
```
http://127.0.0.1:5000
```

That's it! 🎉 The dashboard will start collecting sensor data immediately.

---

## 📡 API Documentation

All API endpoints return JSON (except exports which return files).

### `GET /api/current`
Returns the most recent sensor reading.

**Response:**
```json
{
  "success": true,
  "data": {
    "id": 142,
    "temperature": 26.7,
    "humidity": 58.3,
    "light": 812.4,
    "motion": 0,
    "timestamp": "2024-01-15 14:30:25"
  }
}
```

### `GET /api/history?limit=100`
Returns last N readings formatted for Chart.js.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `limit` | int | 100 | Number of readings to return (10–500) |

### `GET /api/stats`
Returns min/max/average for all sensors, total readings count, and motion event count.

### `GET /api/alerts?limit=20`
Returns recent threshold breach alerts.

### `GET /api/export/csv`
Downloads all sensor data as a timestamped CSV file (`iot_sensor_data_YYYYMMDD_HHMMSS.csv`).

### `GET /api/export/pdf`
Downloads a formatted PDF report with statistics and recent readings.

---

## 🌡️ Sensor Simulation Details

| Sensor | Range | Pattern | Unit |
|---|---|---|---|
| Temperature | 21°C – 33°C | Sine wave (peaks at noon) | Celsius |
| Humidity | 40% – 70% | Inversely correlated with temp | % |
| Light | 0 – 950 | Sine wave (0 at night, peak at 12:30pm) | lux |
| Motion | 0 or 1 | 25% chance 9am–10pm, 5% otherwise | boolean |

**Alert Thresholds:**
| Sensor | High | Low |
|---|---|---|
| Temperature | > 33°C | < 18°C |
| Humidity | > 75% | < 30% |
| Light | > 900 lux | < 10 lux |

---

## 🧪 Testing Individual Components

```bash
# Test the database layer
python database.py

# Test the sensor simulator
python sensor_simulator.py

# Test API endpoints (while app is running)
curl http://127.0.0.1:5000/api/current
curl http://127.0.0.1:5000/api/stats
curl http://127.0.0.1:5000/api/history?limit=10
```

---

## 🔮 Future Enhancements

- [ ] 🔐 User authentication (login system)
- [ ] 📧 Email notifications for sustained alerts
- [ ] 📱 Multiple device/location support
- [ ] 🤖 ML anomaly detection (scikit-learn predictions)
- [ ] 🔌 Real hardware integration (ESP32/Arduino via MQTT)
- [ ] 📲 PWA (Progressive Web App) for mobile install
- [ ] 🌍 Deployment on Render.com / Railway.app

---

## 🎯 Skills Demonstrated

> **Perfect for ECE students to mention in interviews:**

- **Full-Stack Development** — End-to-end from database to frontend
- **RESTful API Design** — Clean, documented HTTP endpoints
- **SQL & Database Design** — Schema design, indexing, CRUD operations
- **Multithreading** — Background sensor loop concurrent with web server
- **Data Visualization** — Real-time charts with Chart.js
- **Responsive Web Design** — CSS Grid/Flexbox, mobile-friendly
- **Python Best Practices** — PEP 8, docstrings, error handling, logging

---

## 🌐 Deployment (Free Options)

| Platform | Ease | Flask Support | Free Tier |
|---|---|---|---|
| [Render.com](https://render.com) | ⭐⭐⭐⭐⭐ | ✅ | ✅ 750hrs/month |
| [PythonAnywhere](https://pythonanywhere.com) | ⭐⭐⭐⭐ | ✅ | ✅ Basic tier |
| [Railway.app](https://railway.app) | ⭐⭐⭐⭐ | ✅ | ✅ Starter plan |

**Recommended: Render.com**
1. Push code to GitHub
2. Connect GitHub repo to Render
3. Set start command: `python main.py`
4. Live URL in ~2 minutes!

---

## 📋 Interview Talking Points

> *"Tell me about this project"*

> "I built a full-stack IoT monitoring dashboard using Python Flask as the backend web framework, SQLite for persistent storage, and vanilla JavaScript with Chart.js for the frontend. The highlight is the multithreaded architecture — a background thread continuously simulates sensor data using mathematical sine wave models to replicate real-world day/night patterns, while the main thread handles HTTP requests. The REST API follows standard JSON conventions, and the frontend uses the modern fetch() API with async/await for non-blocking updates. I also implemented PDF generation using ReportLab and CSV exports. The project demonstrates separation of concerns, proper error handling, SQL injection prevention via parameterized queries, and CSS responsive design."

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

## 👤 Developer

**2nd Year ECE Student** | Full-Stack Developer

*Built with ❤️ for learning and portfolio demonstration*

---

*⭐ If this project helped you, consider giving it a star on GitHub!*
>>>>>>> cf36bfa (First version of My IoT DashBoard using python flask)
