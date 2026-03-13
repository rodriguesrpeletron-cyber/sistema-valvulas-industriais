from datetime import date, datetime, timedelta
import sqlite3

from flask import Flask, flash, g, redirect, render_template, request, url_for

DATABASE = "valvulas.db"
INSPECTION_VALIDITY_DAYS = 365

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-key"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS valves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            valve_type TEXT NOT NULL,
            manufacturer TEXT NOT NULL,
            dn TEXT NOT NULL,
            pressure_class TEXT NOT NULL,
            last_inspection_date TEXT NOT NULL
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS maintenance_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            valve_id INTEGER NOT NULL,
            maintenance_date TEXT NOT NULL,
            service_type TEXT NOT NULL,
            observations TEXT,
            FOREIGN KEY (valve_id) REFERENCES valves (id)
        )
        """
    )
    db.commit()


@app.teardown_appcontext
def close_db(_exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def parse_date(date_str: str) -> date:
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def is_inspection_overdue(last_inspection_str: str) -> bool:
    last_inspection = parse_date(last_inspection_str)
    due_date = last_inspection + timedelta(days=INSPECTION_VALIDITY_DAYS)
    return due_date < date.today()


@app.before_request
def setup_database():
    init_db()


@app.route("/")
def index():
    db = get_db()
    valves = db.execute(
        """
        SELECT id, code, valve_type, manufacturer, dn, pressure_class, last_inspection_date
        FROM valves
        ORDER BY code
        """
    ).fetchall()

    valve_view = []
    for valve in valves:
        overdue = is_inspection_overdue(valve["last_inspection_date"])
        valve_view.append({**dict(valve), "overdue": overdue})

    return render_template("index.html", valves=valve_view)


@app.route("/valves/new", methods=["GET", "POST"])
def create_valve():
    if request.method == "POST":
        code = request.form["code"].strip()
        valve_type = request.form["valve_type"].strip()
        manufacturer = request.form["manufacturer"].strip()
        dn = request.form["dn"].strip()
        pressure_class = request.form["pressure_class"].strip()
        last_inspection_date = request.form["last_inspection_date"].strip()

        db = get_db()
        try:
            db.execute(
                """
                INSERT INTO valves (code, valve_type, manufacturer, dn, pressure_class, last_inspection_date)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (code, valve_type, manufacturer, dn, pressure_class, last_inspection_date),
            )
            db.commit()
            flash("Válvula cadastrada com sucesso.", "success")
            return redirect(url_for("index"))
        except sqlite3.IntegrityError:
            flash("Código de válvula já cadastrado.", "error")

    return render_template("create_valve.html")


@app.route("/maintenance/new", methods=["GET", "POST"])
def create_maintenance():
    db = get_db()
    valves = db.execute("SELECT id, code FROM valves ORDER BY code").fetchall()

    if request.method == "POST":
        valve_id = request.form["valve_id"]
        maintenance_date = request.form["maintenance_date"].strip()
        service_type = request.form["service_type"].strip()
        observations = request.form.get("observations", "").strip()

        db.execute(
            """
            INSERT INTO maintenance_records (valve_id, maintenance_date, service_type, observations)
            VALUES (?, ?, ?, ?)
            """,
            (valve_id, maintenance_date, service_type, observations),
        )
        db.commit()
        flash("Manutenção registrada com sucesso.", "success")
        return redirect(url_for("index"))

    return render_template("create_maintenance.html", valves=valves)


if __name__ == "__main__":
    app.run(debug=True)
