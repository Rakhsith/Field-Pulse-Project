import os, csv, sqlite3
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import pandas as pd

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
DB = BASE / "fieldpulse.db"
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-production")

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def clean_text(value):
    if pd.isna(value) or str(value).strip().lower() in ("", "nan", "none"):
        return ""
    return str(value).strip()

def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS outlets (
      code TEXT PRIMARY KEY, name TEXT, type TEXT, town TEXT, owner TEXT, phone TEXT,
      onboarded TEXT, credit_days TEXT, latitude REAL, longitude REAL, status TEXT
    );
    CREATE TABLE IF NOT EXISTS billing (
      id INTEGER PRIMARY KEY AUTOINCREMENT, outlet_code TEXT, month TEXT, units REAL, value REAL
    );
    CREATE TABLE IF NOT EXISTS bdms (
      code TEXT PRIMARY KEY, name TEXT, territory TEXT, phone TEXT, joined TEXT
    );
    CREATE TABLE IF NOT EXISTS visits (
      id INTEGER PRIMARY KEY AUTOINCREMENT, bdm_code TEXT, outlet_code TEXT, visit_date TEXT,
      check_in TEXT, latitude REAL, longitude REAL, purpose TEXT, duration INTEGER,
      checklist TEXT, collection REAL DEFAULT 0, order_value REAL DEFAULT 0,
      notes TEXT, followup_date TEXT, verified TEXT DEFAULT 'Not captured',
      legacy_id TEXT UNIQUE
    );
    """)
    if conn.execute("SELECT COUNT(*) FROM outlets").fetchone()[0] == 0:
        df = pd.read_csv(DATA/"outlets.csv")
        for _, r in df.iterrows():
            def num(x):
                try: return float(x) if pd.notna(x) and str(x).strip() else None
                except: return None
            conn.execute("INSERT OR REPLACE INTO outlets VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                clean_text(r.get("Outlet Code")), clean_text(r.get("Outlet Name")),
                clean_text(r.get("Type")), clean_text(r.get("Town")),
                clean_text(r.get("Owner Name")), clean_text(r.get("Phone")),
                clean_text(r.get("Onboarded")), clean_text(r.get("Credit Days")),
                num(r.get("Latitude")), num(r.get("Longitude")), clean_text(r.get("Status")) or "Unknown"
            ))
    if conn.execute("SELECT COUNT(*) FROM billing").fetchone()[0] == 0:
        df = pd.read_csv(DATA/"billing-monthly.csv")
        for _, r in df.iterrows():
            conn.execute("INSERT INTO billing(outlet_code,month,units,value) VALUES(?,?,?,?)",
                         (clean_text(r.get("Outlet Code")), clean_text(r.get("Month")),
                          float(r.get("Units") or 0), float(r.get("Value") or 0)))
    # Import the supplied historical visit log once, preserving source IDs.
    # Dates are parsed individually because the source mixes ISO and day/month formats.
    if conn.execute("SELECT COUNT(*) FROM visits").fetchone()[0] == 0:
        visit_df = pd.read_csv(DATA/"visit-log.csv")
        def parse_visit_date(value):
            raw = clean_text(value)
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
                try:
                    return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
                except ValueError:
                    pass
            return None
        for _, r in visit_df.iterrows():
            parsed_date = parse_visit_date(r.get("Visit Date"))
            if not parsed_date:
                continue
            duration = pd.to_numeric(r.get("Duration (mins)"), errors="coerce")
            conn.execute("""INSERT OR IGNORE INTO visits
                (bdm_code,outlet_code,visit_date,check_in,purpose,duration,notes,verified,legacy_id)
                VALUES(?,?,?,?,?,?,?,?,?)""", (
                clean_text(r.get("BDM Code")), clean_text(r.get("Outlet Code")),
                parsed_date, clean_text(r.get("Check In")), clean_text(r.get("Purpose")),
                int(duration) if pd.notna(duration) else None,
                clean_text(r.get("Remarks")), "Historical record – not GPS verified",
                clean_text(r.get("Visit ID"))
            ))
    if conn.execute("SELECT COUNT(*) FROM bdms").fetchone()[0] == 0:
        df = pd.read_csv(DATA/"bdms.csv")
        for _, r in df.iterrows():
            conn.execute("INSERT OR REPLACE INTO bdms VALUES (?,?,?,?,?)", (
                clean_text(r.get("BDM Code")), clean_text(r.get("Name")),
                clean_text(r.get("Territory")), clean_text(r.get("Phone")),
                clean_text(r.get("Joined"))
            ))
    conn.commit()
    conn.close()

@app.route("/")
def dashboard():
    conn = db()
    total = conn.execute("SELECT COUNT(*) FROM outlets").fetchone()[0]
    billed = conn.execute("SELECT COUNT(DISTINCT outlet_code) FROM billing").fetchone()[0]
    visits = conn.execute("SELECT COUNT(*) FROM visits").fetchone()[0]
    bdm_count = conn.execute("SELECT COUNT(*) FROM bdms").fetchone()[0]
    months = conn.execute("SELECT month, SUM(value) total, COUNT(DISTINCT outlet_code) outlets FROM billing GROUP BY month ORDER BY month").fetchall()
    recent = conn.execute("""SELECT v.*, o.name outlet_name, b.name bdm_name FROM visits v
                           LEFT JOIN outlets o ON o.code=v.outlet_code LEFT JOIN bdms b ON b.code=v.bdm_code
                           ORDER BY v.visit_date DESC, v.id DESC LIMIT 6""").fetchall()
    priority = conn.execute("""SELECT o.code,o.name,o.town,o.type,COALESCE(MAX(b.month),'No billing') last_billing,
                         COALESCE(SUM(b.value),0) total_value FROM outlets o LEFT JOIN billing b ON b.outlet_code=o.code
                         GROUP BY o.code ORDER BY total_value ASC LIMIT 8""").fetchall()
    conn.close()
    return render_template("dashboard.html", total=total, billed=billed, visits=visits,
                           bdm_count=bdm_count, months=months, recent=recent, priority=priority)

@app.route("/outlets")
def outlets():
    q = request.args.get("q","").strip()
    town = request.args.get("town","").strip()
    conn = db()
    sql = """SELECT o.*, COALESCE(SUM(b.value),0) billing_total, MAX(b.month) last_billing
             FROM outlets o LEFT JOIN billing b ON b.outlet_code=o.code WHERE 1=1"""
    args=[]
    if q:
        sql += " AND (o.name LIKE ? OR o.code LIKE ? OR o.owner LIKE ?)"
        args += [f"%{q}%"]*3
    if town:
        sql += " AND o.town LIKE ?"; args.append(f"%{town}%")
    sql += " GROUP BY o.code ORDER BY billing_total DESC LIMIT 300"
    rows=conn.execute(sql,args).fetchall()
    towns=conn.execute("SELECT DISTINCT town FROM outlets WHERE town<>'' ORDER BY town").fetchall()
    conn.close()
    return render_template("outlets.html", rows=rows, q=q, town=town, towns=towns)

@app.route("/outlet/<code>")
def outlet_detail(code):
    conn=db()
    outlet=conn.execute("SELECT * FROM outlets WHERE code=?",(code,)).fetchone()
    if not outlet:
        conn.close(); return "Outlet not found",404
    billing=conn.execute("SELECT * FROM billing WHERE outlet_code=? ORDER BY month",(code,)).fetchall()
    history=conn.execute("SELECT v.*,b.name bdm_name FROM visits v LEFT JOIN bdms b ON b.code=v.bdm_code WHERE outlet_code=? ORDER BY id DESC LIMIT 10",(code,)).fetchall()
    conn.close()
    return render_template("outlet.html", outlet=outlet, billing=billing, history=history)

@app.route("/visit", methods=["GET","POST"])
def visit():
    conn=db()
    bdms=conn.execute("SELECT * FROM bdms ORDER BY name").fetchall()
    outlets=conn.execute("SELECT code,name,town,type,latitude,longitude FROM outlets ORDER BY name").fetchall()
    if request.method=="POST":
        checklist="; ".join(request.form.getlist("checklist"))
        conn.execute("""INSERT INTO visits(bdm_code,outlet_code,visit_date,check_in,latitude,longitude,
                     purpose,duration,checklist,collection,order_value,notes,followup_date,verified)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            request.form.get("bdm_code"), request.form.get("outlet_code"),
            request.form.get("visit_date") or datetime.now().strftime("%Y-%m-%d"),
            request.form.get("check_in") or datetime.now().strftime("%H:%M"),
            request.form.get("latitude") or None, request.form.get("longitude") or None,
            request.form.get("purpose"), request.form.get("duration") or None,
            checklist, request.form.get("collection") or 0, request.form.get("order_value") or 0,
            request.form.get("notes"), request.form.get("followup_date"),
            request.form.get("verified") or "Not captured"
        ))
        conn.commit(); conn.close()
        flash("Visit saved successfully.")
        return redirect(url_for("dashboard"))
    conn.close()
    return render_template("visit.html", bdms=bdms, outlets=outlets)

@app.route("/api/outlet/<code>")
def api_outlet(code):
    conn=db()
    row=conn.execute("SELECT latitude,longitude FROM outlets WHERE code=?",(code,)).fetchone()
    conn.close()
    return jsonify(dict(row) if row else {})

@app.route("/health")
def health():
    return {"status":"ok","app":"FieldPulse"}

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)), debug=True)
