# Database Setup Guide (MySQL Workbench)

This guide walks through setting up the EcoWatch AI database using MySQL
Workbench. Do these steps before running the Flask app.

## Step 1: Open a connection

1. Launch MySQL Workbench.
2. Click your local MySQL connection (or create one pointing to `localhost`,
   port `3306`, user `root`).

## Step 2: Run the schema script

1. Go to **File > Open SQL Script** and open `database/01_schema.sql`.
2. Click the lightning bolt (Execute) to run the whole script.
3. This creates:
   - the `ecowatch_ai` database
   - tables: `barangays`, `users`, `waste_categories`, `waste_reports`,
     `report_status_history`, `notifications`, `collection_schedules`,
     `feedback`, `audit_logs`
   - three reporting views

The script drops existing objects first, so it is safe to re-run if you need a
clean reset.

## Step 3: Run the seed data script

1. Open `database/02_seed_data.sql`.
2. Execute it.
3. This inserts:
   - the 16 barangays of Parañaque City (with map coordinates)
   - the four waste categories with display colors
   - a few sample collection schedules

## Step 4: Confirm the tables

1. Click the refresh icon in the **Schemas** panel.
2. Expand `ecowatch_ai > Tables` and confirm the tables are there.
3. Run `SELECT * FROM barangays;` and confirm 16 rows.

## Step 5: Create the demo users

User accounts are created by a Python script, not by the SQL files, because the
passwords need to be securely hashed. From the project root, with your virtual
environment active and `.env` configured, run:

```bash
python scripts/seed_users.py
```

This creates the demo accounts and a small set of sample reports.

## Step 6: Confirm demo accounts

Run this in Workbench:

```sql
SELECT full_name, email, role FROM users;
```

You should see the system admin, city officer, two barangay admins, and a
resident. All of them use the password `password123`.

## Notes

- The Flask app reads connection details from your `.env` file, not from
  Workbench.
- If you ever want to start over, just re-run `01_schema.sql` then
  `02_seed_data.sql` then `seed_users.py`.
