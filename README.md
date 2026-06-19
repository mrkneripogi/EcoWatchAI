# EcoWatch AI

**Intelligent Waste Monitoring and Collection Assistance System for Parañaque City**

EcoWatch AI is a full-stack web application that lets residents report waste
incidents with a photo and location. An AI component classifies the waste type,
flags severity, and routes the report to the correct barangay for faster
cleanup. Barangay admins manage reports and collection schedules, city officers
monitor citywide trends, and a system administrator manages accounts.

This project was built for **COMP 019 (Application Development)** at the
Polytechnic University of the Philippines, Parañaque City Campus.

---

## 1. Overview

The system has four user roles working together:

- **Residents** submit waste reports and track them from pending to resolved.
- **Barangay Admins** handle reports for their own barangay and plan collection.
- **City Officers** view citywide analytics and export data.
- **System Admin** manages users, barangays, and reviews audit logs.

When a report is submitted, the AI classifier assigns a waste category, a
severity level, a confidence score, and a priority score. The app then creates a
ticket, records the first status entry, and notifies the resident.

---

## 2. Features

- Photo-based waste reporting with drag and drop upload and live preview
- AI waste classification into Biodegradable, Recyclable, Hazardous, or Residual
- Automatic severity rating (Low, Moderate, High) and priority scoring
- Works with OR without a trained TensorFlow model (keyword fallback included)
- Role-based dashboards for residents, barangay admins, city officers, and admin
- Report status workflow with full timeline history
- Collection schedule planning per barangay
- Interactive hotspot maps using Leaflet and OpenStreetMap
- Analytics charts using Chart.js (by status, category, severity, barangay, trend)
- In-app notifications for residents
- CSV export of reports for city officers
- Resident feedback and rating on resolved reports
- Audit logging of important actions
- Green and beige glassmorphism interface with subtle animations
- Responsive layout for mobile and desktop

---

## 3. Tech Stack

- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-Login
- **Database:** MySQL (via PyMySQL)
- **Auth:** Werkzeug password hashing
- **Templating:** Jinja2
- **Front end:** HTML, CSS, vanilla JavaScript
- **Charts:** Chart.js
- **Maps:** Leaflet + OpenStreetMap
- **Optional AI:** TensorFlow + OpenCV (the app runs fine without them)

---

## 4. User Roles

| Role | Access |
|------|--------|
| resident | Submit reports, view own reports, notifications, feedback |
| barangay_admin | Manage reports and schedules for their assigned barangay |
| city_officer | Citywide read-only analytics, all reports, CSV export |
| system_admin | Manage users and barangays, view audit logs |

---

## 5. Folder Structure

```
ecowatch-ai/
├── app/
│   ├── __init__.py            # application factory
│   ├── models.py              # SQLAlchemy models
│   ├── routes/                # blueprints (auth, resident, admin, city, sysadmin, api)
│   ├── services/              # classifier, uploads, analytics, exports, etc.
│   ├── static/                # css, js, uploaded images
│   └── templates/             # Jinja2 templates
├── database/
│   ├── 01_schema.sql          # tables + views
│   ├── 02_seed_data.sql       # barangays, categories, schedules
│   └── README_DATABASE.md     # MySQL Workbench setup steps
├── models/
│   └── README_MODEL.md        # how to plug in a TensorFlow model
├── scripts/
│   └── seed_users.py          # demo accounts + sample reports
├── config.py
├── extensions.py
├── app.py                     # entry point
├── requirements.txt
└── .env.example
```

---

## 6. Database Setup (MySQL Workbench)

1. Open MySQL Workbench and connect to your local MySQL server.
2. Open `database/01_schema.sql` and run it. This creates the `ecowatch_ai`
   database, all tables, and the reporting views.
3. Open `database/02_seed_data.sql` and run it. This inserts the 16 Parañaque
   barangays, the four waste categories, and a few sample collection schedules.
4. Confirm the tables exist under the `ecowatch_ai` schema.

A more detailed walk-through is in `database/README_DATABASE.md`.

---

## 7. Environment Configuration

1. Copy `.env.example` to `.env`.
2. Fill in your MySQL credentials:

```
SECRET_KEY=any-long-random-string
DB_HOST=localhost
DB_PORT=3306
DB_NAME=ecowatch_ai
DB_USER=root
DB_PASSWORD=your_mysql_password
```

---

## 8. Install and Run

```bash
# 1. Create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create the demo accounts and sample reports
python scripts/seed_users.py

# 4. Run the app
python app.py
```

Then open **http://localhost:5000** in your browser.

---

## 9. Demo Accounts

All demo accounts use the password **`password123`**.

| Role | Email |
|------|-------|
| System Admin | admin@ecowatch.test |
| City Officer | city@ecowatch.test |
| Barangay Admin (Don Bosco) | donbosco.admin@ecowatch.test |
| Barangay Admin (BF Homes) | bfhomes.admin@ecowatch.test |
| Resident | resident@ecowatch.test |

---

## 10. How AI Classification Works

The classifier lives in `app/services/classifier.py` and runs in one of two
modes automatically:

**Mode A — TensorFlow model (if present).**
If a model file exists at `models/waste_classifier.h5` and TensorFlow is
installed, the uploaded image is resized to 224x224 and passed to the model. The
predicted class and confidence are used directly.

**Mode B — Keyword fallback (default).**
If there is no model file or TensorFlow is not installed, the classifier reads
the report description and filename and matches them against keyword sets for
each waste category. It then assigns a category, a severity based on hazard and
urgency keywords, a confidence estimate, and a priority score.

This means **the project runs out of the box** with no model file. You can add a
real model later without changing any other code.

---

## 11. Plugging in a TensorFlow Model

1. Train or download a Keras image classifier with four output classes in this
   order: Biodegradable, Recyclable, Hazardous, Residual.
2. Save it as `models/waste_classifier.h5`.
3. Uncomment `tensorflow` and `opencv-python` in `requirements.txt` and install
   them.
4. Restart the app. The classifier switches to Mode A automatically.

More detail is in `models/README_MODEL.md`.

---

## 12. Security Features

- Passwords are hashed with Werkzeug, never stored in plain text
- Role-based access control on every protected route
- Residents can only view their own reports
- Barangay admins can only act on reports in their own barangay
- File upload validation by extension and size, with randomized file names
- Audit logging of logins, status changes, and admin actions
- Server-side form validation

---

## 13. Troubleshooting

**Cannot connect to MySQL.** Check the `DB_*` values in `.env`, make sure MySQL
is running, and confirm the `ecowatch_ai` database was created in step 6.

**`Access denied for user`.** Wrong DB username or password in `.env`.

**Login fails for demo accounts.** Run `python scripts/seed_users.py`. Demo
users are created by that script, not by the SQL files.

**Images do not show.** Confirm `app/static/uploads/` exists and is writable.

**Charts or maps are blank.** They need an internet connection because Chart.js,
Leaflet, and the map tiles load from a CDN.

---

## 14. Future Improvements

- Train and ship a production TensorFlow waste classifier
- Email or SMS notifications
- Mobile app version
- Route optimization for collection trucks
- Public transparency dashboard for residents
