# CIU Renewable Energy Management System

A web-based Renewable Energy Management System developed for Cyprus International University (CIU).

The system provides centralized management of renewable energy sites, energy systems, assets, energy readings, maintenance activities, alerts, and energy targets.

## 1. Main Features

- User authentication and password hashing.
- Role-Based Access Control (RBAC).
- Energy site and system management.
- Asset management and status tracking.
- Energy readings and monitoring.
- Maintenance management.
- Automatic alerts for faulty assets.
- Energy targets management.
- Interactive dashboards and reports.
- Charts, filtering, and CSV export.

## 2. Technologies

**Backend**
- Python
- Flask
- Flask-SQLAlchemy
- Flask-Login
- Flask-WTF
- Flask-Limiter

**Database**
- PostgreSQL
- SQLAlchemy
- psycopg2

**Frontend**
- HTML5, CSS3, JavaScript
- Bootstrap 5
- Chart.js

**Development Tools**
- Visual Studio Code
- pgAdmin 4

## 3. Project Structure

```text
CIU_Renewable_Energy_Project/
|
|-- Backend/
|   |-- app/
|   |   |-- routes/
|   |   |-- templates/
|   |   |-- static/
|   |   |-- models.py
|   |   |-- decorators.py
|   |   |-- __init__.py
|   |
|   |-- config/
|   |   |-- config.py
|   |
|   |-- .env.example
|   |-- requirements.txt
|   |-- set_initial_passwords.py
|
|-- Database/
|   |-- database_schema.sql
|   |-- inserting_values.sql
|   |-- views.sql
|   |-- stored_procedures.sql
|   |-- Triggers.sql
|
|-- Documentation/
|-- Frontend/
|-- .gitignore
|-- README.txt
```

**Important:** Do not include virtual environment folders (`venv`, `.venv`), Python cache folders (`__pycache__`), `.pyc` files, or the private `.env` file in the submitted project or public repository.

Keep `.env.example` so other users can configure their own environment.

## 4. Database Setup

Make sure PostgreSQL is installed and running.

Create a database named:

```sql
CREATE DATABASE ciu_renewable_energy;
```

Open pgAdmin 4, connect to the PostgreSQL server, select the `ciu_renewable_energy` database, and execute the SQL files in the following order:

1. `Database/database_schema.sql`
2. `Database/inserting_values.sql`
3. `Database/views.sql`
4. `Database/stored_procedures.sql`
5. `Database/Triggers.sql`

The `inserting_values.sql` file initially inserts temporary values into the six users' `password_hash` fields. These are placeholders, not usable password hashes.

Do not attempt to log in before completing the password initialization step in Section 7.

## 5. Environment Configuration

Inside the `Backend` directory, create a file named `.env` by copying `.env.example`.

Configure the variables using your own local PostgreSQL credentials:

```env
SECRET_KEY=replace_with_a_secure_random_key
DB_USER=your_postgresql_username
DB_PASSWORD=your_postgresql_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ciu_renewable_energy
```

Generate a strong, random, private `SECRET_KEY`.

Keep `.env` on your local computer. Never upload it to GitHub or include it in the submitted project ZIP.

The `.env.example` file contains placeholders only and can safely be shared.

## 6. Installation

Open PowerShell and change to the `Backend` directory:

```powershell
cd path\to\CIU_Renewable_Energy_Project\Backend
```

Create a virtual environment:

```powershell
python -m venv venv
```

Activate the virtual environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Install the required dependencies:

```powershell
python -m pip install -r requirements.txt
```

If PowerShell blocks virtual environment activation, use the appropriate execution-policy setting for your machine or activate the environment through Command Prompt:

```cmd
venv\Scripts\activate.bat
```

## 7. Initialize the Six User Passwords

After completing the database setup, configuring `Backend/.env`, activating the virtual environment, and installing the dependencies, run the following command from the `Backend` directory:

```powershell
python set_initial_passwords.py
```

The script:

- Checks that all six expected user accounts exist.
- Prompts you to enter and confirm a password for each account.
- Requires passwords to contain at least eight characters.
- Hides password input while typing.
- Generates password hashes using Werkzeug.
- Updates the password hashes in the database after explicit confirmation.

The six demonstration account emails are:

- `admin@ciu.edu`
- `admin2@ciu.edu`
- `technician1@ciu.edu`
- `technician2@ciu.edu`
- `manager1@ciu.edu`
- `manager2@ciu.edu`

Use the passwords you set when logging in.

The script does not recover or display previously configured passwords.

## 8. Running the Application

Before starting the application, make sure that:

- PostgreSQL is running.
- The `ciu_renewable_energy` database has been created and initialized.
- `Backend/.env` is configured correctly.
- The virtual environment is activated.
- Required dependencies are installed.
- Passwords for the six demonstration accounts have been initialized.

Run the application from the `Backend` directory:

```powershell
python -m flask --app app run --no-reload
```

Open the application in your browser:

```text
http://127.0.0.1:5000/login
```

The command above uses Flask's development server and is intended for local development and academic demonstration.

A production WSGI server is required for production deployment.

## 9. User Roles

**Admin**
- User management.
- Management of sites, systems, and assets.
- Access to administrative operations.
- Monitoring alerts and maintenance.
- Access to reports and analytics.

**Technician**
- Maintenance operations.
- Energy reading operations.
- Asset status management.
- Monitoring relevant alerts.

**University Management**
- Access to management dashboards.
- Monitoring energy production and consumption.
- Reviewing energy targets.
- Access to reports and analytics.

## 10. Database Components

The database contains nine main tables:

1. roles
2. users
3. energy_sites
4. energy_systems
5. assets
6. energy_readings
7. maintenance
8. alerts
9. energy_targets

Database features include:

- Primary Keys and Foreign Keys.
- Unique and Check Constraints.
- Indexes and Composite Foreign Keys.
- PostgreSQL Views.
- Stored Procedures.
- Triggers.

## 11. Security Features

- Password hashing using Werkzeug.
- Flask-Login authentication.
- Role-Based Access Control.
- CSRF protection.
- Login rate limiting.
- Environment-based configuration.
- Protected database credentials.
- Inactive account restrictions.

## 12. GitHub Repository

The project source code is maintained in the following GitHub repository:

**Repository:** 22411383/CIU-Renewable-Energy-Management-System

## 13. Project Information

- **Project:** CIU Renewable Energy Management System
- **Institution:** Cyprus International University
- **Course:** CMPE344 – Database Management Systems and Programming II
- **Academic Year:** 2026/2027
- **Project Type:** Web-Based Database Management System
- **Database:** PostgreSQL
- **Backend:** Python Flask

---

