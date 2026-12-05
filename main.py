# ============================================================
# FILE 1 — config.py
# ============================================================
import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "kirio-ganti-di-produksi")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///kirio.db")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "elking")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Seif@2024Strong")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "elking@kirio.local")

# ---------- Data Pembayaran ----------
PAYMENT_NUMBER = "01104215244"
PAYMENT_NAME = "seif"
DEV_CHANNEL_URL = "https://t.me/ELKING_HA"
DEV_ACCOUNT_URL = "https://t.me/V_1001_V"

# ---------- Harga Default ----------
DEFAULT_POINT_PRICE = 15       # 15 pound = 3 operasi
DEFAULT_POINTS_PER_PACK = 3

# ============================================
# 🌐 Proxy Bright Data
# ============================================
PROXY_HOST = "brd.superproxy.io"
PROXY_PORT = 44445
PROXY_USER_BASE = "brd-customer-hl_b998496a-zone-datacenter_proxy4"
PROXY_PASS = "uanxfubn57ax"

PROXY_IPS = [
    "45.154.123.91",
    "45.154.121.17",
    "103.151.58.21",
    "103.151.59.216",
    "45.154.120.167",
]

PROXY_ENABLED = os.getenv("PROXY_ENABLED", "true").lower() == "true"


def get_proxy_url(ip_index: int = 0) -> str:
    """Bangun URL proxy dengan IP tertentu dari daftar"""
    ip = PROXY_IPS[ip_index % len(PROXY_IPS)]
    user = f"{PROXY_USER_BASE}-ip-{ip}"
    return f"http://{user}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}"


# ============================================================
# FILE 2 — database.py
# ============================================================
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    points = db.Column(db.Integer, default=0)
    is_admin = db.Column(db.Boolean, default=False)
    is_banned = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "points": self.points,
            "is_admin": self.is_admin,
            "is_banned": self.is_banned,
        }


class RedeemCode(db.Model):
    __tablename__ = "redeem_codes"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    points = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Integer, default=0)
    used = db.Column(db.Boolean, default=False, index=True)
    used_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)


class SolveLog(db.Model):
    __tablename__ = "solve_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                        nullable=False, index=True)
    platform = db.Column(db.String(32))
    subject = db.Column(db.String(120))
    status = db.Column(db.String(32), default="running")
    points_used = db.Column(db.Integer, default=1)
    duration = db.Column(db.Integer, default=0)
    progress_text = db.Column(db.String(255), default="")
    progress_pct = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class PaymentRequest(db.Model):
    __tablename__ = "payment_requests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"),
                        nullable=False, index=True)
    sender_name = db.Column(db.String(120))
    sender_number = db.Column(db.String(32))
    amount = db.Column(db.Integer)
    points = db.Column(db.Integer)
    screenshot_url = db.Column(db.String(255))
    status = db.Column(db.String(32), default="pending", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)


class Setting(db.Model):
    __tablename__ = "settings"

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.String(255))


def get_setting(key, default=None):
    s = Setting.query.get(key)
    return s.value if s else default


def set_setting(key, value):
    s = Setting.query.get(key)
    if s:
        s.value = str(value)
    else:
        db.session.add(Setting(key=key, value=str(value)))
    db.session.commit()


# ============================================================
# FILE 3 — auth.py
# ============================================================
import re
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import (LoginManager, UserMixin, login_user,
                         logout_user, login_required, current_user)
from database import db, User

auth_bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Silakan login terlebih dahulu"


class LoginUser(UserMixin):
    def __init__(self, u):
        self.id = u.id
        self.username = u.username
        self.email = u.email
        self.is_admin = u.is_admin
        self.points = u.points
        self.is_banned = u.is_banned


@login_manager.user_loader
def load_user(uid):
    u = User.query.get(int(uid))
    return LoginUser(u) if u else None


def init_login(app):
    login_manager.init_app(app)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        u = User.query.filter(
            (User.username == username) | (User.email == username.lower())
        ).first()
        if not u or not u.check_password(password):
            flash("Data login salah", "error")
            return render_template("login.html")
        if u.is_banned:
            flash("Akun kamu diblokir. Hubungi dukungan.", "error")
            return render_template("login.html")
        login_user(LoginUser(u))
        return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        if not re.match(r"^[a-zA-Z0-9_]{3,20}$", username):
            flash("Username: 3-20 huruf/angka saja", "error")
            return render_template("register.html")
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", email):
            flash("Email tidak valid", "error")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password minimal 6 karakter", "error")
            return render_template("register.html")
        if password != confirm:
            flash("Konfirmasi password tidak cocok", "error")
            return render_template("register.html")
        if User.query.filter(
            (User.username == username) | (User.email == email)
        ).first():
            flash("Username atau email sudah dipakai", "error")
            return render_template("register.html")

        u = User(username=username, email=email)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        flash("Akun berhasil dibuat! Silakan login", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


# ============================================================
# FILE 4 — admin.py
# ============================================================
import secrets
import string
from functools import wraps
from datetime import datetime

from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, jsonify)
from flask_login import login_required, current_user

from database import (db, User, RedeemCode, SolveLog,
                      PaymentRequest, get_setting, set_setting)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(f):
    @wraps(f)
    @login_required
    def wrapper(*a, **kw):
        if not current_user.is_admin:
            flash("Hanya untuk developer", "error")
            return redirect(url_for("main.dashboard"))
        return f(*a, **kw)
    return wrapper


@admin_bp.route("/")
@admin_required
def panel():
    stats = {
        "users": User.query.count(),
        "banned": User.query.filter_by(is_banned=True).count(),
        "codes_total": RedeemCode.query.count(),
        "codes_used": RedeemCode.query.filter_by(used=True).count(),
        "codes_available": RedeemCode.query.filter_by(used=False).count(),
        "revenue": db.session.query(
            db.func.sum(RedeemCode.price)
        ).filter_by(used=True).scalar() or 0,
        "solves": SolveLog.query.count(),
        "solves_success": SolveLog.query.filter_by(status="success").count(),
        "solves_failed": SolveLog.query.filter_by(status="failed").count(),
        "pending_pays": PaymentRequest.query.filter_by(status="pending").count(),
        "points_total": db.session.query(
            db.func.sum(User.points)
        ).scalar() or 0,
    }
    users = User.query.order_by(User.id.desc()).limit(20).all()
    codes = RedeemCode.query.order_by(RedeemCode.id.desc()).limit(30).all()
    payments = PaymentRequest.query.order_by(
        PaymentRequest.id.desc()).limit(10).all()
    return render_template(
        "admin.html",
        stats=stats, users=users, codes=codes, payments=payments,
        point_price=get_setting("point_price", "15"),
        points_pack=get_setting("points_pack", "3"),
    )


@admin_bp.route("/generate_codes", methods=["POST"])
@admin_required
def generate_codes():
    count = int(request.form.get("count", 1))
    points = int(request.form.get("points", 3))
    price = int(request.form.get("price", 15))
    prefix = request.form.get("prefix", "KIRIO").upper()
    count = min(max(count, 1), 200)

    for _ in range(count):
        raw = "".join(
            secrets.choice(string.ascii_uppercase + string.digits)
            for _ in range(10)
        )
        code = f"{prefix}-{raw[:5]}-{raw[5:]}"
        c = RedeemCode(
            code=code, points=points, price=price,
            created_by=current_user.id
        )
        db.session.add(c)
    db.session.commit()
    flash(f"✅ Berhasil membuat {count} kode ({points} operasi / {price}pound)", "success")
    return redirect(url_for("admin.panel"))


@admin_bp.route("/settings", methods=["POST"])
@admin_required
def update_settings():
    set_setting("point_price", request.form.get("point_price", 15))
    set_setting("points_pack", request.form.get("points_pack", 3))
    flash("Pengaturan disimpan", "success")
    return redirect(url_for("admin.panel"))


@admin_bp.route("/user/<int:uid>/ban")
@admin_required
def ban_user(uid):
    u = User.query.get_or_404(uid)
    if u.is_admin:
        flash("Tidak bisa memblokir admin", "error")
    else:
        u.is_banned = not u.is_banned
        db.session.commit()
        flash(f"{'Diblokir' if u.is_banned else 'Dibuka blokir'} {u.username}", "success")
    return redirect(url_for("admin.panel"))


@admin_bp.route("/user/<int:uid>/add_points", methods=["POST"])
@admin_required
def add_points(uid):
    u = User.query.get_or_404(uid)
    n = int(request.form.get("points", 0))
    u.points += n
    db.session.commit()
    flash(f"Ditambahkan {n} operasi ke {u.username}", "success")
    return redirect(url_for("admin.panel"))


@admin_bp.route("/codes/export")
@admin_required
def export_codes():
    codes = RedeemCode.query.filter_by(used=False).all()
    text = "\n".join(
        f"{c.code} | {c.points} operasi | {c.price}pound" for c in codes
    )
    return f"<pre style='color:#fff;background:#000;padding:20px'>{text}</pre>"


@admin_bp.route("/payment/<int:pid>/approve", methods=["POST"])
@admin_required
def approve_payment(pid):
    p = PaymentRequest.query.get_or_404(pid)
    if p.status != "pending":
        flash("Permintaan sudah diproses", "error")
        return redirect(url_for("admin.panel"))
    u = User.query.get(p.user_id)
    if u:
        u.points += p.points
    p.status = "approved"
    p.reviewed_at = datetime.utcnow()
    db.session.commit()
    flash(f"✅ Permintaan diterima, {p.points} operasi ditambahkan", "success")
    return redirect(url_for("admin.panel"))


@admin_bp.route("/payment/<int:pid>/reject", methods=["POST"])
@admin_required
def reject_payment(pid):
    p = PaymentRequest.query.get_or_404(pid)
    if p.status != "pending":
        flash("Permintaan sudah diproses", "error")
        return redirect(url_for("admin.panel"))
    p.status = "rejected"
    p.reviewed_at = datetime.utcnow()
    db.session.commit()
    flash("Permintaan ditolak", "success")
    return redirect(url_for("admin.panel"))


@admin_bp.route("/proxy_status")
@admin_required
def proxy_status():
    from solver import PROXY_MGR
    from config import PROXY_IPS, PROXY_ENABLED
    status = [{"ip": ip, "ok": ip not in PROXY_MGR.failed_ips}
              for ip in PROXY_IPS]
    return jsonify({"enabled": PROXY_ENABLED, "ips": status})


@admin_bp.route("/test_proxy")
@admin_required
def test_proxy():
    import requests
    from config import get_proxy_url, PROXY_IPS
    results = []
    for i, ip in enumerate(PROXY_IPS):
        url = get_proxy_url(i)
        proxies = {"http": url, "https": url}
        try:
            r = requests.get("https://api.ipify.org?format=json",
                             proxies=proxies, timeout=10)
            ok = r.status_code == 200
            exit_ip = r.json().get("ip", "?") if ok else "-"
        except Exception as e:
            ok = False
            exit_ip = str(e)[:50]
        results.append({"ip": ip, "ok": ok, "exit_ip": exit_ip})
    return jsonify(results)


# ============================================================
# FILE 5 — solver.py
# ============================================================
# (Salin solver.py penuh dari jawaban sebelumnya — ProxyManager + QureoClient +
#  SPXClient + run_qureo + run_spx + run_all_subjects dengan status_callback.
#  Tidak ada perubahan logika; hanya komentar yang bisa diterjemahkan jika perlu.)


# ============================================================
# FILE 6 — app.py
# ============================================================
import threading
import time
import os
from datetime import datetime

from flask import (Flask, render_template, request, redirect,
                   url_for, flash, jsonify, Blueprint, send_from_directory)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from config import (SECRET_KEY, DATABASE_URL, PAYMENT_NUMBER,
                    PAYMENT_NAME, DEV_CHANNEL_URL, DEV_ACCOUNT_URL,
                    ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_EMAIL)
from database import (db, User, RedeemCode, SolveLog,
                      PaymentRequest, get_setting, set_setting)
from auth import auth_bp, init_login
from admin import admin_bp
from solver import run_qureo, run_spx, run_all_subjects

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

db.init_app(app)
init_login(app)
app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)

main = Blueprint("main", __name__)


@main.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("auth.login"))


@main.route("/dashboard")
@login_required
def dashboard():
    u = User.query.get(current_user.id)
    logs = SolveLog.query.filter_by(
        user_id=current_user.id
    ).order_by(SolveLog.id.desc()).limit(10).all()
    return render_template(
        "dashboard.html", logs=logs, user=u,
        point_price=get_setting("point_price", "15"),
        points_pack=get_setting("points_pack", "3"),
    )


@main.route("/redeem", methods=["GET", "POST"])
@login_required
def redeem():
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        c = RedeemCode.query.filter_by(code=code, used=False).first()
        if not c:
            flash("❌ Kode tidak valid atau sudah dipakai", "error")
            return render_template("redeem.html")
        c.used = True
        c.used_by = current_user.id
        c.used_at = datetime.utcnow()
        u = User.query.get(current_user.id)
        u.points += c.points
        db.session.commit()
        flash(f"✅ Berhasil mengisi {c.points} operasi! Saldo kamu sekarang {u.points}", "success")
        return redirect(url_for("main.dashboard"))
    return render_template("redeem.html")


@main.route("/packages")
@login_required
def packages():
    return render_template(
        "packages.html",
        payment_number=PAYMENT_NUMBER,
        payment_name=PAYMENT_NAME,
        point_price=get_setting("point_price", "15"),
        points_pack=get_setting("points_pack", "3"),
        dev_channel=DEV_CHANNEL_URL,
    )


@main.route("/solve", methods=["GET", "POST"])
@login_required
def solve():
    u = User.query.get(current_user.id)
    if request.method == "POST":
        platform = request.form.get("platform")
        subject = request.form.get("subject", "javascript")
        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")

        if u.points < 1:
            flash("Saldo kamu kosong! Silakan isi dulu", "error")
            return redirect(url_for("main.packages"))
        if not login_id or not password:
            flash("Masukkan data akun", "error")
            return render_template("solve.html", points=u.points)

        u.points -= 1
        log = SolveLog(user_id=u.id, platform=platform,
                       subject=subject, status="running",
                       points_used=1)
        db.session.add(log)
        db.session.commit()
        log_id = log.id

        def worker():
            start = time.time()

            def status_cb(done, total, text):
                l = SolveLog.query.get(log_id)
                if l:
                    l.progress_text = str(text)[:250]
                    l.progress_pct = int((done / max(total, 1)) * 100)
                    l.duration = int(time.time() - start)
                    db.session.commit()

            try:
                if platform == "spx":
                    res = run_spx(login_id, password,
                                  status_callback=status_cb)
                    ok = res.get("success", False)
                elif platform == "all":
                    res = run_all_subjects(login_id, password,
                                           status_callback=status_cb)
                    ok = any(v.get("success") for k, v in res.items()
                             if isinstance(v, dict) and k != "grade")
                else:
                    res = run_qureo(login_id, password, subject,
                                    status_callback=status_cb)
                    ok = res.get("success", False)

                l = SolveLog.query.get(log_id)
                l.status = "success" if ok else "failed"
                l.duration = int(time.time() - start)
                l.progress_pct = 100 if ok else l.progress_pct
                l.progress_text = "Berhasil" if ok else "Gagal"
                db.session.commit()
            except Exception as e:
                l = SolveLog.query.get(log_id)
                l.status = "failed"
                l.progress_text = str(e)[:200]
                l.duration = int(time.time() - start)
                db.session.commit()

        threading.Thread(target=worker, daemon=True).start()
        flash("🚀 Proses dimulai! Pantau progres di bawah", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("solve.html", points=u.points)


@main.route("/api/logs")
@login_required
def api_logs():
    logs = SolveLog.query.filter_by(
        user_id=current_user.id
    ).order_by(SolveLog.id.desc()).limit(20).all()
    return jsonify([{
        "id": l.id,
        "platform": l.platform,
        "subject": l.subject,
        "status": l.status,
        "duration": l.duration,
        "progress_text": l.progress_text,
        "progress_pct": l.progress_pct,
        "date": l.created_at.strftime("%Y-%m-%d %H:%M"),
    } for l in logs])


@main.route("/payment/upload", methods=["POST"])
@login_required
def payment_upload():
    sender_name = request.form.get("sender_name", "").strip()
    sender_number = request.form.get("sender_number", "").strip()
    amount = int(request.form.get("amount", 15))
    points = int(request.form.get("points", 3))
    file = request.files.get("screenshot")

    if not sender_name or not sender_number or not file:
        flash("Lengkapi data dan unggah tangkapan layar", "error")
        return redirect(url_for("main.packages"))

    filename = f"{current_user.id}_{int(time.time())}_{secure_filename(file.filename)}"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    p = PaymentRequest(
        user_id=current_user.id,
        sender_name=sender_name,
        sender_number=sender_number,
        amount=amount,
        points=points,
        screenshot_url=f"/static/uploads/{filename}",
        status="pending",
    )
    db.session.add(p)
    db.session.commit()
    flash("✅ Permintaan diterima! Akan direview segera", "success")
    return redirect(url_for("main.dashboard"))


app.register_blueprint(main)

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username=ADMIN_USERNAME).first():
        admin = User(
            username=ADMIN_USERNAME,
            email=ADMIN_EMAIL,
            is_admin=True,
        )
        admin.set_password(ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()
        print(f"✅ Admin dibuat: {ADMIN_USERNAME}")

    if not get_setting("point_price"):
        set_setting("point_price", "15")
    if not get_setting("points_pack"):
        set_setting("points_pack", "3")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)


# ============================================================
# FILE 7 — requirements.txt
# ============================================================
# Flask==3.0.0
# Flask-Login==0.6.3
# Flask-SQLAlchemy==3.1.1
# Werkzeug==3.0.1
# requests==2.31.0
# python-dotenv==1.0.0
# gunicorn==21.2.0

# ============================================================
# FILE 8 — .env
# ============================================================
# SECRET_KEY=ganti-dengan-32-karakter-random
# DATABASE_URL=sqlite:///kirio.db
# ADMIN_USERNAME=elking
# ADMIN_PASSWORD=Seif@2024Strong
# ADMIN_EMAIL=elking@kirio.local
# PROXY_ENABLED=true

# ============================================================
# FILE 9 — Procfile
# ============================================================
# web: gunicorn app:app

# ============================================================
# FILE 10 — .gitignore
# ============================================================
# __pycache__/
# *.pyc
# .env
# *.db
# venv/
# instance/
# .DS_Store
# .idea/
# .vscode/

# ============================================================
# TEMPLATES — terjemahan label
# ============================================================
# base.html    → navbar: Beranda / Solve / Isi Saldo / Kode / Panel Admin / Keluar
# login.html   → "Masuk", "Belum punya akun? Daftar sekarang"
# register.html→ "Buat Akun", "Sudah punya akun? Masuk"
# dashboard.html → "Selamat datang", "Saldo kamu", "Mulai Solve", "Isi VIP", "Aktifkan Kode"
# solve.html   → "Mulai Solve Otomatis", "Platform", "Mata Pelajaran", "ID Siswa", "Kata Sandi"
# packages.html→ "Langganan VIP", "Langkah Pembelian", "Nomor Vodafone Cash"
# redeem.html  → "Gunakan Kode Isi Ulang"
# admin.html   → "Panel Developer", "Buat Kode Baru", "Pengaturan Harga", "Daftar Pengguna"

# ============================================================
# BOOTSTRAP
# ============================================================
# python -m venv venv
# source venv/bin/activate      (linux/mac) | venv\Scripts\activate (windows)
# pip install -r requirements.txt
# python app.py                 → http://127.0.0.1:5000
# Login: elking / Seif@2024Strong
#
# GITHUB:
# git init && git add . && git commit -m "Kirio web v1 (ID)"
# git remote add origin https://github.com/USERNAME/kirio-web.git
# git push -u origin main
#
# RENDER:
# New Web Service → build: pip install -r requirements.txt
#                   start: gunicorn app:app
#                   env vars dari .env