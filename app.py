import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-in-production")

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "schemesdb"),
    )

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access the admin area.", "warning")
            return redirect(url_for("login", next=request.path))
        if not session.get("is_admin"):
            flash("Administrator access is required.", "danger")
            return redirect(url_for("home"))
        return view(*args, **kwargs)
    return wrapped

@app.teardown_appcontext
def close_db(_error=None):
    # Connections are opened and closed inside each route/helper.
    pass

@app.route("/")
def home():
    conn = get_db(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS total FROM schemes")
    total_schemes = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(*) AS total FROM category")
    total_categories = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(*) AS total FROM ministry")
    total_ministries = cur.fetchone()["total"]
    cur.close(); conn.close()
    return render_template("home.html", total_schemes=total_schemes,
                           total_categories=total_categories, total_ministries=total_ministries)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password of at least 8 characters.", "danger")
            return render_template("register.html")
        conn = get_db(); cur = conn.cursor()
        try:
            cur.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                (name, email, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        except mysql.connector.IntegrityError:
            conn.rollback()
            flash("An account with that email already exists.", "danger")
        finally:
            cur.close(); conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db(); cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, name, password_hash, is_admin FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close(); conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["is_admin"] = bool(user["is_admin"])
            return redirect(request.args.get("next") or url_for("home"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))

@app.route("/category/<int:category_id>")
def category_view(category_id):
    conn = get_db(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, name FROM category WHERE id=%s", (category_id,))
    category = cur.fetchone()
    if not category:
        cur.close(); conn.close()
        return render_template("404.html"), 404
    cur.execute("""
        SELECT s.id, s.name, s.description, c.name AS category_name
        FROM schemes s LEFT JOIN category c ON c.id=s.category_id
        WHERE s.category_id=%s ORDER BY s.name
    """, (category_id,))
    schemes = cur.fetchall()
    cur.close(); conn.close()
    return render_template("scheme_list.html", schemes=schemes, heading=category["name"])

@app.route("/filter")
def filter_schemes():
    age = request.args.get("age", type=int)
    income = request.args.get("income", type=float)
    gender = request.args.get("gender", "").upper()
    state_id = request.args.get("state_id", type=int)
    category_id = request.args.get("category_id", type=int)
    search = request.args.get("q", "").strip()

    conditions, params = [], []
    if search:
        conditions.append("(s.name LIKE %s OR s.description LIKE %s)")
        params.extend([f"%{search}%", f"%{search}%"])
    if age is not None:
        conditions += ["(e.min_age IS NULL OR e.min_age <= %s)",
                       "(e.max_age IS NULL OR e.max_age >= %s)"]
        params += [age, age]
    if income is not None:
        conditions.append("(e.max_annual_income IS NULL OR e.max_annual_income >= %s)")
        params.append(income)
    if gender in {"MALE", "FEMALE", "TRANSGENDER", "OTHER"}:
        conditions.append("(e.gender = 'ALL' OR e.gender = %s)")
        params.append(gender)
    if category_id:
        conditions.append("s.category_id = %s"); params.append(category_id)
    if state_id:
        conditions.append("""
            (EXISTS (SELECT 1 FROM scheme_type st WHERE st.scheme_id=s.id AND st.state_id=%s)
             OR EXISTS (SELECT 1 FROM scheme_type st WHERE st.scheme_id=s.id AND st.state_id=1))
        """)
        params.append(state_id)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    conn = get_db(); cur = conn.cursor(dictionary=True)
    sql = f"""
        SELECT DISTINCT s.id, s.name, s.description, c.name AS category_name
        FROM schemes s
        LEFT JOIN category c ON c.id=s.category_id
        LEFT JOIN eligibility e ON e.scheme_id=s.id
        {where}
        ORDER BY s.name
    """
    cur.execute(sql, tuple(params))
    schemes = cur.fetchall()
    cur.execute("SELECT id, name FROM state ORDER BY name")
    states = cur.fetchall()
    cur.execute("SELECT id, name FROM category ORDER BY name")
    categories = cur.fetchall()
    cur.close(); conn.close()
    return render_template("filter.html", schemes=schemes, states=states,
                           categories=categories, selected=request.args, search=search)

@app.route("/scheme/<int:scheme_id>")
def scheme_detail(scheme_id):
    conn = get_db(); cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT s.*, c.name AS category_name, m.name AS ministry_name
        FROM schemes s
        LEFT JOIN category c ON c.id=s.category_id
        LEFT JOIN ministry m ON m.id=s.ministry_id
        WHERE s.id=%s
    """, (scheme_id,))
    scheme = cur.fetchone()
    if not scheme:
        cur.close(); conn.close()
        return render_template("404.html"), 404
    cur.execute("""
        SELECT min_age, max_age, gender, max_annual_income, eligibility_description
        FROM eligibility WHERE scheme_id=%s
    """, (scheme_id,))
    eligibility = cur.fetchall()
    cur.execute("""
        SELECT st.name FROM state st
        JOIN scheme_type x ON x.state_id=st.id
        WHERE x.scheme_id=%s ORDER BY st.name
    """, (scheme_id,))
    applicable_states = [r["name"] for r in cur.fetchall()]
    cur.close(); conn.close()
    return render_template("scheme_detail.html", scheme=scheme,
                           eligibility=eligibility, applicable_states=applicable_states)


def admin_form_data():
    conn = get_db(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, name FROM category ORDER BY name")
    categories = cur.fetchall()
    cur.execute("SELECT id, name FROM ministry ORDER BY name")
    ministries = cur.fetchall()
    cur.close(); conn.close()
    return categories, ministries


def scheme_form_values():
    return {
        "name": request.form.get("name", "").strip(),
        "description": request.form.get("description", "").strip(),
        "benefits": request.form.get("benefits", "").strip(),
        "documents_required": request.form.get("documents_required", "").strip(),
        "application_process": request.form.get("application_process", "").strip(),
        "application_url": request.form.get("application_url", "").strip() or None,
        "ministry_id": request.form.get("ministry_id", type=int) or None,
        "category_id": request.form.get("category_id", type=int) or None,
        "last_apply_date": request.form.get("last_apply_date") or None,
    }


@app.route("/admin/schemes")
@admin_required
def admin_schemes():
    conn = get_db(); cur = conn.cursor(dictionary=True)
    cur.execute("""SELECT s.id, s.name, c.name AS category_name, m.name AS ministry_name
                   FROM schemes s LEFT JOIN category c ON c.id=s.category_id
                   LEFT JOIN ministry m ON m.id=s.ministry_id ORDER BY s.name""")
    schemes = cur.fetchall()
    cur.close(); conn.close()
    return render_template("admin_schemes.html", schemes=schemes)


@app.route("/admin/schemes/new", methods=["GET", "POST"])
@admin_required
def admin_scheme_new():
    categories, ministries = admin_form_data()
    if request.method == "POST":
        data = scheme_form_values()
        if not data["name"]:
            flash("Scheme name is required.", "danger")
        else:
            conn = get_db(); cur = conn.cursor()
            cur.execute("""INSERT INTO schemes
                (name, description, benefits, documents_required, application_process,
                 application_url, ministry_id, category_id, last_apply_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (data["name"], data["description"], data["benefits"], data["documents_required"],
                 data["application_process"], data["application_url"], data["ministry_id"],
                 data["category_id"], data["last_apply_date"]))
            conn.commit(); cur.close(); conn.close()
            flash("Scheme added successfully.", "success")
            return redirect(url_for("admin_schemes"))
    return render_template("admin_scheme_form.html", scheme=None, categories=categories, ministries=ministries)


@app.route("/admin/schemes/<int:scheme_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_scheme_edit(scheme_id):
    categories, ministries = admin_form_data()
    conn = get_db(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM schemes WHERE id=%s", (scheme_id,))
    scheme = cur.fetchone()
    if not scheme:
        cur.close(); conn.close()
        return render_template("404.html"), 404
    if request.method == "POST":
        data = scheme_form_values()
        if not data["name"]:
            flash("Scheme name is required.", "danger")
        else:
            cur.execute("""UPDATE schemes SET name=%s, description=%s, benefits=%s,
                documents_required=%s, application_process=%s, application_url=%s,
                ministry_id=%s, category_id=%s, last_apply_date=%s WHERE id=%s""",
                (data["name"], data["description"], data["benefits"], data["documents_required"],
                 data["application_process"], data["application_url"], data["ministry_id"],
                 data["category_id"], data["last_apply_date"], scheme_id))
            conn.commit(); cur.close(); conn.close()
            flash("Scheme updated successfully.", "success")
            return redirect(url_for("admin_schemes"))
    cur.close(); conn.close()
    return render_template("admin_scheme_form.html", scheme=scheme, categories=categories, ministries=ministries)


@app.route("/admin/schemes/<int:scheme_id>/delete", methods=["POST"])
@admin_required
def admin_scheme_delete(scheme_id):
    conn = get_db(); cur = conn.cursor()
    cur.execute("DELETE FROM schemes WHERE id=%s", (scheme_id,))
    deleted = cur.rowcount
    conn.commit(); cur.close(); conn.close()
    flash("Scheme deleted." if deleted else "Scheme not found.", "success" if deleted else "warning")
    return redirect(url_for("admin_schemes"))


if __name__ == "__main__":
    app.run(debug=True)
