import os, sqlite3, secrets, json
from datetime import datetime
from functools import wraps
from io import BytesIO
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
try:
    import qrcode
except ImportError:
    qrcode = None

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "orders.db")
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "REPLACE_WITH_LONG_RANDOM_SECRET")
ADMIN_PIN = os.environ.get("ADMIN_PIN", "CHANGE-ME-2468")
BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
UPI_ID = os.environ.get("UPI_ID", "")  # Example: yourname@bank
UPI_NAME = os.environ.get("UPI_NAME", "Maa Annapurna Hindu Hotel")

MENU = [
    {"section_bn":"ভাতের থালি", "section_en":"Rice Thali", "items":[
        ("সবজি ভাত থালি","Vegetable Rice Thali",70),
        ("রুই মাছ ভাত থালি","Rui Fish Rice Thali",110),
        ("ভোলা মাছ ভাত থালি","Bhola Fish Rice Thali",120),
        ("চিকেন ভাত থালি (২ পিস চিকেনসহ)","Chicken Rice Thali (2 Pieces)",150)]},
    {"section_bn":"মাছ", "section_en":"Fish", "items":[("শুধু রুই মাছ","Rui Fish Curry (Without Rice)",40)]},
    {"section_bn":"চিকেন", "section_en":"Chicken", "items":[("ফুল চিকেন (শুধু চিকেন)","Full Chicken Portion (Without Rice)",160)]},
    {"section_bn":"ডাল ও সবজি", "section_en":"Dal & Vegetables", "items":[
        ("হাফ সবজি","Half Vegetable Curry",25),("হাফ ডাল","Half Dal",30),("হাফ মিক্স ভাজি","Half Mixed Fried Vegetables",40)]},
    {"section_bn":"ডিমের আইটেম", "section_en":"Egg Specials", "items":[
        ("সিঙ্গেল ডিম অমলেট","Single Egg Omelette",25),("ডাবল ডিম অমলেট","Double Egg Omelette",50),
        ("সিঙ্গেল ডিম কারি","Single Egg Curry",25),("ডাবল ডিম কারি","Double Egg Curry",50),
        ("ডিম তরকা (হাফ)","Egg Tadka (Half)",50),("ডিম তরকা (ফুল)","Egg Tadka (Full)",90),
        ("ডাবল ডিমের ভুজিয়া","Double Egg Bhurji",50)]},
    {"section_bn":"রুটি", "section_en":"Roti", "items":[("রুটি (প্রতি পিস)","Roti (Per Piece)",6)]},
    {"section_bn":"পানীয় ও মিষ্টান্ন", "section_en":"Beverages & Desserts", "items":[
        ("কোল্ড ড্রিংকস","Cold Drinks",20),("মিনারেল ওয়াটার (১ লিটার)","Mineral Water (1 Litre)",20),
        ("মিনারেল ওয়াটার (২ লিটার)","Mineral Water (2 Litres)",30),("মিষ্টি দই","Sweet Curd",30),
        ("আইসক্রিম","Ice Cream",None)]}
]
FLAT_ITEMS = [item for sec in MENU for item in sec["items"]]

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL,
          table_no TEXT NOT NULL, payment_method TEXT NOT NULL, payment_status TEXT NOT NULL,
          note TEXT, items TEXT NOT NULL, total INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'New',
          created_at TEXT NOT NULL)""")

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    return render_template("menu.html", menu=MENU, upi_configured=bool(UPI_ID))

@app.route("/place-order", methods=["POST"])
def place_order():
    name = request.form.get("name","").strip()[:80]
    phone = request.form.get("phone","").strip()[:20]
    table_no = request.form.get("table_no","").strip()[:12]
    payment_method = request.form.get("payment_method","Cash")
    note = request.form.get("note","").strip()[:400]
    if not name or not phone or not table_no:
        flash("নাম, ফোন নম্বর ও টেবিল নম্বর লিখুন।")
        return redirect(url_for("index"))
    if payment_method not in ("Cash","UPI"):
        flash("সঠিক পেমেন্ট পদ্ধতি নির্বাচন করুন।")
        return redirect(url_for("index"))
    if payment_method == "UPI" and not UPI_ID:
        flash("UPI পেমেন্ট এখনো সেট আপ করা হয়নি। Cash নির্বাচন করুন।")
        return redirect(url_for("index"))
    selected, total = [], 0
    for idx, (bn,en,price) in enumerate(FLAT_ITEMS):
        try: qty = max(0, min(30, int(request.form.get(f"qty_{idx}","0"))))
        except ValueError: qty = 0
        if qty:
            if price is None:
                selected.append(f"{bn} / {en} × {qty} (দাম দোকান থেকে নিশ্চিত হবে)")
            else:
                selected.append(f"{bn} / {en} × {qty} — ₹{price*qty}")
                total += price*qty
    if not selected:
        flash("অন্তত একটি খাবার নির্বাচন করুন।")
        return redirect(url_for("index"))
    created = datetime.now().strftime("%d-%m-%Y %I:%M %p")
    with db() as con:
        cur = con.execute("""INSERT INTO orders(name,phone,table_no,payment_method,payment_status,note,items,total,status,created_at)
          VALUES(?,?,?,?,?,?,?,?,?,?)""",
          (name,phone,table_no,payment_method,"Pending" if payment_method=="UPI" else "Pay at counter",note,
           "\n".join(selected),total,"New",created))
        oid = cur.lastrowid
    upi_link = None
    if payment_method == "UPI":
        from urllib.parse import urlencode
        upi_link = "upi://pay?" + urlencode({"pa":UPI_ID,"pn":UPI_NAME,"am":str(total),"cu":"INR","tn":f"Order {oid}"})
    return render_template("confirmation.html", order_id=oid, name=name, total=total,
                           payment_method=payment_method, upi_link=upi_link, upi_configured=bool(UPI_ID))

@app.route("/admin/login", methods=["GET","POST"])
def admin_login():
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("pin",""), ADMIN_PIN):
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("PIN সঠিক নয়। আবার চেষ্টা করুন।")
    return render_template("login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))

@app.route("/admin")
@admin_required
def admin():
    with db() as con:
        orders = con.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 250").fetchall()
    return render_template("admin.html", orders=orders)

@app.route("/admin/orders")
@admin_required
def admin_orders():
    with db() as con:
        orders = con.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 250").fetchall()
    return jsonify([dict(o) for o in orders])

@app.route("/admin/status/<int:oid>", methods=["POST"])
@admin_required
def update_status(oid):
    status = request.form.get("status","New")
    paystatus = request.form.get("payment_status","")
    allowed = ["New","Accepted","Preparing","Ready","Completed","Cancelled"]
    if status not in allowed: return "Invalid status", 400
    with db() as con:
        if paystatus in ("Pending","Paid","Pay at counter"):
            con.execute("UPDATE orders SET status=?, payment_status=? WHERE id=?", (status,paystatus,oid))
        else:
            con.execute("UPDATE orders SET status=? WHERE id=?", (status,oid))
    return redirect(url_for("admin"))

@app.route("/qr.png")
def qr():
    if qrcode is None: return "Install requirements.txt first.", 500
    buf=BytesIO(); qrcode.make(BASE_URL+"/").save(buf,format="PNG"); buf.seek(0)
    return send_file(buf,mimetype="image/png")

@app.route("/manifest.webmanifest")
def manifest():
    return jsonify({"name":"Maa Annapurna Admin","short_name":"Maa Annapurna","start_url":"/admin/login",
      "display":"standalone","background_color":"#f7f5ef","theme_color":"#173b35",
      "icons":[{"src":"/static/icon.svg","sizes":"any","type":"image/svg+xml","purpose":"any maskable"}]})

@app.route("/service-worker.js")
def sw():
    return send_file(os.path.join(APP_DIR,"static","service-worker.js"),mimetype="application/javascript")

@app.route("/health")
def health(): return {"ok":True}

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=False)
