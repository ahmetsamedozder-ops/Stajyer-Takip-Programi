from io import BytesIO
import re

from flask import Blueprint, current_app, jsonify, render_template, request, send_file, redirect, url_for
from flask_login import current_user, login_required, login_user, logout_user
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from werkzeug.security import check_password_hash, generate_password_hash

from app.models import Attendance, Company, DailyActivity, Internship, Stajyer, User, db
from datetime import datetime

main_bp = Blueprint("main", __name__)
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
company_bp = Blueprint("company", __name__, url_prefix="/company")
stajyer_bp = Blueprint("stajyer", __name__, url_prefix="/stajyer")
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


ALLOWED_DOMAINS = ['gmail.com', 'hotmail.com', 'yahoo.com', 'outlook.com', 'icloud.com']


def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False
    domain = email.split('@')[1]
    return domain in ALLOWED_DOMAINS


def stajyer_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "stajyer":
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated_function


def company_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "company":
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated_function


# ===== MAIN =====

@main_bp.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok"})


# ===== AUTH =====

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("auth/register.html")

    email = request.form.get("email")
    password = request.form.get("password")
    role = request.form.get("role")

    if not email or not password or not role:
        return render_template("auth/register.html", error="Tüm alanları doldurun!")

    if role not in ["stajyer", "company"]:
        return render_template("auth/register.html", error="Geçersiz rol!")

    # Mail domain kontrolü
    if not validate_email(email):
        return render_template("auth/register.html", error="Geçersiz email! Gmail, Hotmail, Yahoo, Outlook veya iCloud kullanın.")

    # Şifre uzunluk kontrolü
    if len(password) < 6:
        return render_template("auth/register.html", error="Şifre en az 6 karakter olmalıdır!")

    if User.query.filter_by(email=email).first():
        return render_template("auth/register.html", error="Bu email zaten kayıtlı!")

    user = User(email=email, role=role)
    user.set_password(password)

    db.session.add(user)
    db.session.flush()

    if role == "company":
        company_name = request.form.get("company_name", "Şirket")
        address = request.form.get("address", "")
        # DÜZELTME 1: company_name→name, address→location
        company = Company(
            user_id=user.id,
            name=company_name,
            location=address
        )
        db.session.add(company)

    elif role == "stajyer":
        full_name = request.form.get("full_name", "")
        student_id = request.form.get("student_id", "")
        university = request.form.get("university", "")
        stajyer = Stajyer(
            user_id=user.id,
            full_name=full_name,
            student_id=student_id,
            university=university
        )
        db.session.add(stajyer)

    db.session.commit()
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth/login.html")

    email = request.form.get("email")
    password = request.form.get("password")

    if not email or not password:
        return render_template("auth/login.html", error="Email ve şifre gerekli")

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password_hash, password):
        return render_template("auth/login.html", error="Email veya şifre yanlış")

    from flask import session
    session.permanent = True
    login_user(user, remember=True)

    if user.role == "admin":
        return redirect(url_for("admin.admin_dashboard"))
    elif user.role == "company":
        return redirect(url_for("company.company_dashboard"))
    else:
        return redirect(url_for("stajyer.stajyer_dashboard"))


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.index"))


@auth_bp.route("/me", methods=["GET"])
@login_required
def get_current_user():
    return jsonify({"id": current_user.id, "email": current_user.email, "role": current_user.role}), 200


# ===== COMPANY =====




@company_bp.route("/dashboard", methods=["GET"])
@login_required
@company_required
def company_dashboard():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return jsonify({"error": "Company not found"}), 404

    pending_activities = (
        db.session.query(DailyActivity)
        .join(Internship, DailyActivity.internship_id == Internship.id)
        .filter(Internship.company_id == company.id, DailyActivity.status == "pending")
        .order_by(DailyActivity.date.desc())
        .all()
    )

    total_activities = (
        db.session.query(DailyActivity)
        .join(Internship, DailyActivity.internship_id == Internship.id)
        .filter(Internship.company_id == company.id)
        .count()
    )
    approved_activities = (
        db.session.query(DailyActivity)
        .join(Internship, DailyActivity.internship_id == Internship.id)
        .filter(Internship.company_id == company.id, DailyActivity.status == "approved")
        .count()
    )
    rejected_activities = (
        db.session.query(DailyActivity)
        .join(Internship, DailyActivity.internship_id == Internship.id)
        .filter(Internship.company_id == company.id, DailyActivity.status == "rejected")
        .count()
    )

    internships = Internship.query.filter_by(company_id=company.id).all()

    from app.models import EvaluationLetter
    from datetime import date
    evaluation_status = {}
    for internship in internships:
        existing = EvaluationLetter.query.filter_by(internship_id=internship.id).first()
        staj_bitti = internship.end_date and internship.end_date.date() <= date.today()
        evaluation_status[internship.id] = {
            "yapildi": existing is not None,
            "staj_bitti": staj_bitti
        }

    return render_template(
        "company/dashboard.html",
        company=company,
        activities=pending_activities,
        pending_activities=len(pending_activities),
        total_activities=total_activities,
        approved_activities=approved_activities,
        rejected_activities=rejected_activities,
        internships=internships,
        evaluation_status=evaluation_status,
    )


@company_bp.route("/activities", methods=["GET"])
@login_required
@company_required
def company_activities():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return jsonify({"error": "Company not found"}), 404

    activities = (
        db.session.query(DailyActivity)
        .join(Internship, DailyActivity.internship_id == Internship.id)
        .filter(Internship.company_id == company.id)
        .order_by(DailyActivity.date.desc())
        .all()
    )

    return render_template(
        "company/activities.html",
        company=company,
        activities=activities,
        total_activities=len(activities),
        pending_count=len([a for a in activities if a.status == "pending"]),
        approved_count=len([a for a in activities if a.status == "approved"]),
        rejected_count=len([a for a in activities if a.status == "rejected"]),
    )


@company_bp.route("/attendance", methods=["GET"])
@login_required
@company_required
def company_attendance():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return jsonify({"error": "Company not found"}), 404

    attendances = (
        db.session.query(Attendance)
        .join(Internship, Attendance.internship_id == Internship.id)
        .filter(Internship.company_id == company.id)
        .order_by(Attendance.date.desc())
        .all()
    )

    return render_template(
        "company/attendance.html",
        company=company,
        attendances=attendances,
        total_records=len(attendances),
        total_present=len([a for a in attendances if a.attended]),
        total_hours=sum([a.hours_worked or 0 for a in attendances]),
    )


@company_bp.route("/activity/create", methods=["POST"])
@login_required
@company_required
def create_activity():
    data = request.get_json() or {}
    internship_id = data.get("internship_id")
    activity_date = data.get("date")
    description = data.get("description")
    category = data.get("category")

    if not all([internship_id, activity_date, description, category]):
        return jsonify({"error": "Missing required fields"}), 400

    internship = Internship.query.get(internship_id)
    if (
        not internship
        or internship.company_id != Company.query.filter_by(user_id=current_user.id).first().id
    ):
        return jsonify({"error": "Unauthorized"}), 403

    activity = DailyActivity(
        internship_id=internship_id,
        date=datetime.fromisoformat(activity_date).date(),
        activity_description=description,
        category=category,
        status="pending",
    )
    db.session.add(activity)
    db.session.commit()
    return jsonify({"message": "Activity created", "activity_id": activity.id}), 201


@company_bp.route("/activity/pending", methods=["GET"])
@login_required
@company_required
def pending_activities():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return jsonify({"error": "Company not found"}), 404

    activities = (
        db.session.query(DailyActivity)
        .join(Internship)
        .filter(Internship.company_id == company.id, DailyActivity.status == "pending")
        .all()
    )

    return jsonify({
        "pending_count": len(activities),
        "activities": [
            {
                "id": a.id,
                "stajyer_name": a.internship.stajyer.full_name,
                "date": a.date.isoformat(),
                "description": a.activity_description,
                "category": a.category,
            }
            for a in activities
        ],
    }), 200


@company_bp.route("/activity/<int:activity_id>/approve", methods=["POST"])
@login_required
@company_required
def approve_activity(activity_id):
    data = request.get_json(silent=True) or {}
    notes = data.get("notes") or request.form.get("notes", "")

    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Activity not found"}), 404

    company = Company.query.filter_by(user_id=current_user.id).first()
    if activity.internship.company_id != company.id:
        return jsonify({"error": "Unauthorized"}), 403

    activity.status = "approved"
    activity.company_notes = notes
    db.session.commit()

    # Form submit ise dashboard'a yönlendir, AJAX ise JSON dön
    if request.is_json:
        return jsonify({"message": "Activity approved"}), 200
    return redirect(url_for("company.company_dashboard"))


@company_bp.route("/activity/<int:activity_id>/reject", methods=["POST"])
@login_required
@company_required
def reject_activity(activity_id):
    data = request.get_json(silent=True) or {}
    reason = data.get("reason") or request.form.get("reason", "")

    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Activity not found"}), 404

    company = Company.query.filter_by(user_id=current_user.id).first()
    if activity.internship.company_id != company.id:
        return jsonify({"error": "Unauthorized"}), 403

    activity.status = "rejected"
    activity.company_notes = reason
    db.session.commit()

    if request.is_json:
        return jsonify({"message": "Activity rejected"}), 200
    return redirect(url_for("company.company_dashboard"))


@company_bp.route("/attendance/create", methods=["GET", "POST"])
@login_required
@company_required
def create_attendance():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return redirect(url_for("company.company_dashboard"))

    internship_id = request.form.get("internship_id", type=int)
    att_date = request.form.get("date")
    check_in = request.form.get("check_in")
    check_out = request.form.get("check_out")
    notes = request.form.get("notes", "")

    if not all([internship_id, att_date, check_in, check_out]):
        return redirect(url_for("company.company_dashboard"))

    internship = Internship.query.get(internship_id)
    if not internship or internship.company_id != company.id:
        return redirect(url_for("company.company_dashboard"))

    from datetime import time as dtime
    try:
        ci = dtime.fromisoformat(check_in)
        co = dtime.fromisoformat(check_out)
    except ValueError:
        h, m = check_in.split(":")
        ci = dtime(int(h), int(m))
        h, m = check_out.split(":")
        co = dtime(int(h), int(m))
    hours = (co.hour * 60 + co.minute - ci.hour * 60 - ci.minute) / 60

    try:
        att_date_parsed = datetime.strptime(att_date, "%Y-%m-%d").date()
    except ValueError:
        att_date_parsed = datetime.strptime(att_date, "%d.%m.%Y").date()

    attendance = Attendance(
        internship_id=internship_id,
        date=att_date_parsed,
        attended=True,
        check_in=ci,
        check_out=co,
        hours_worked=round(hours, 2),
        notes=notes,
    )
    db.session.add(attendance)
    db.session.commit()
    return redirect(url_for("company.company_dashboard"))


# ===== STAJYER =====

@stajyer_bp.route("/dashboard", methods=["GET"])
@login_required
@stajyer_required
def stajyer_dashboard():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    internship_ids = [i.id for i in internships]

    attendances = Attendance.query.filter(Attendance.internship_id.in_(internship_ids)).all()
    approved_activities = DailyActivity.query.filter(
        DailyActivity.internship_id.in_(internship_ids),
        DailyActivity.status == "approved",
    ).all()

    total_days = len([a for a in attendances if a.attended and a.status == "approved"])
    total_hours = sum([a.hours_worked or 0 for a in attendances if a.status == "approved"])

    all_activities = DailyActivity.query.filter(
        DailyActivity.internship_id.in_(internship_ids)
    ).order_by(DailyActivity.date.desc()).all()

    return render_template(
        "intern/dashboard.html",
        stajyer=stajyer,
        internships=internships,
        total_internships=len(internships),
        total_days=total_days,
        total_hours=total_hours,
        approved_activities=len(approved_activities),
        activities=all_activities,
    )


@stajyer_bp.route("/profile", methods=["GET", "POST"])
@login_required
@stajyer_required
def stajyer_profile():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return redirect(url_for("stajyer.stajyer_dashboard"))

    if request.method == "POST":
        stajyer.full_name = request.form.get("full_name")
        stajyer.student_id = request.form.get("student_id")
        stajyer.university = request.form.get("university")
        db.session.commit()
        return redirect(url_for("stajyer.stajyer_dashboard"))

    return render_template("intern/profile.html", stajyer=stajyer)


@stajyer_bp.route("/activities", methods=["GET"])
@login_required
@stajyer_required
def stajyer_activities():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    internship_ids = [i.id for i in internships]

    activities = (
        DailyActivity.query.filter(DailyActivity.internship_id.in_(internship_ids))
        .order_by(DailyActivity.date.desc())
        .all()
    )

    return render_template(
        "intern/activities.html",
        stajyer=stajyer,
        activities=activities,
        total_activities=len(activities),
        pending_count=len([a for a in activities if a.status == "pending"]),
        approved_count=len([a for a in activities if a.status == "approved"]),
        rejected_count=len([a for a in activities if a.status == "rejected"]),
    )


@stajyer_bp.route("/attendance", methods=["GET"])
@login_required
@stajyer_required
def stajyer_attendance():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    internship_ids = [i.id for i in internships]

    attendances = (
        Attendance.query.filter(Attendance.internship_id.in_(internship_ids))
        .order_by(Attendance.date.desc())
        .all()
    )

    total_days = len([a for a in attendances if a.attended])
    total_hours = sum([a.hours_worked or 0 for a in attendances])

    return render_template(
        "intern/attendance.html",
        stajyer=stajyer,
        attendances=attendances,
        total_days=total_days,
        total_hours=total_hours,
    )


@stajyer_bp.route("/stats", methods=["GET"])
@login_required
@stajyer_required
def get_stajyer_stats():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    internship_ids = [i.id for i in internships]

    attendances = Attendance.query.filter(Attendance.internship_id.in_(internship_ids)).all()
    approved_activities = DailyActivity.query.filter(
        DailyActivity.internship_id.in_(internship_ids),
        DailyActivity.status == "approved",
    ).all()

    total_days = len([a for a in attendances if a.attended and a.status == "approved"])
    total_hours = sum([a.hours_worked or 0 for a in attendances if a.status == "approved"])

    return jsonify({
        "total_internships": len(internships),
        "total_days": total_days,
        "total_hours": total_hours,
        "approved_activities": len(approved_activities),
    })


@stajyer_bp.route("/activities/list", methods=["GET"])
@login_required
@stajyer_required
def get_activities_list():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    internship_ids = [i.id for i in internships]

    activities = DailyActivity.query.filter(
        DailyActivity.internship_id.in_(internship_ids)
    ).order_by(DailyActivity.date.desc()).all()

    return jsonify({"activities": [
        {
            "id": a.id,
            "date": str(a.date),
            "description": a.activity_description,
            "status": a.status
        }
        for a in activities
    ]})


@stajyer_bp.route("/activity/create", methods=["POST"])
@login_required
@stajyer_required
def create_activity():
    date = request.form.get("date")
    description = request.form.get("description")
    category = request.form.get("category", "Other")

    try:
        try:
            activity_date = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            activity_date = datetime.strptime(date, "%d.%m.%Y").date()

        stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
        if not stajyer:
            return jsonify({"error": "Stajyer bulunamadı"}), 404

        internship = Internship.query.filter_by(stajyer_id=stajyer.id).first()
        if not internship:
            return jsonify({"error": "Internship bulunamadı. Lütfen yöneticinizle iletişime geçin."}), 404

        activity = DailyActivity(
            internship_id=internship.id,
            date=activity_date,
            activity_description=description,
            category=category,
            status="pending"
        )
        db.session.add(activity)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Aktivite başarıyla eklendi",
            "activity_id": activity.id
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@stajyer_bp.route("/activity/<int:activity_id>/delete", methods=["DELETE"])
@login_required
@stajyer_required
def delete_activity(activity_id):
    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Aktivite bulunamadı"}), 404
    if activity.status != "pending":
        return jsonify({"error": "Sadece beklemede olan aktiviteleri silebilirsiniz"}), 403

    try:
        db.session.delete(activity)
        db.session.commit()
        return jsonify({"success": True, "message": "Aktivite silindi"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@stajyer_bp.route("/activity/<int:activity_id>/update", methods=["POST"])
@login_required
@stajyer_required
def update_activity(activity_id):
    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Aktivite bulunamadı"}), 404
    if activity.status != "pending":
        return jsonify({"error": "Sadece beklemede olan aktiviteleri düzenleyebilirsiniz"}), 403

    try:
        date = request.form.get("date")
        description = request.form.get("description")

        if date:
            try:
                activity.date = datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                activity.date = datetime.strptime(date, "%d.%m.%Y").date()
        if description:
            activity.activity_description = description

        db.session.commit()
        return jsonify({
            "success": True,
            "message": "Aktivite güncellendi",
            "date": str(activity.date),
            "description": activity.activity_description
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# DÜZELTME 4: Certificate route stajyer_bp'ye taşındı (/stajyer/certificate)
@stajyer_bp.route("/certificate", methods=["GET"])
@login_required
@stajyer_required
def intern_certificate():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    if not internships:
        return jsonify({"error": "Internship not found"}), 404

    internship_ids = [i.id for i in internships]
    attendances = Attendance.query.filter(Attendance.internship_id.in_(internship_ids)).all()
    total_hours = sum([a.hours_worked or 0 for a in attendances])

    completion_date = max(
        [i.end_date or i.start_date for i in internships if i.start_date is not None],
        default=datetime.utcnow(),
    )

    pdf_buffer = BytesIO()
    pdf_canvas = canvas.Canvas(pdf_buffer, pagesize=letter)
    width, height = letter

    # Turkce karakter destekli font
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont("Arial", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"))
    pdfmetrics.registerFont(TTFont("Arial-Bold", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"))
    pdf_canvas.setFillColor(HexColor("#6b5b95"))
    pdf_canvas.rect(0, height - 160, width, 160, fill=1, stroke=0)

    # Alt dekoratif bant
    pdf_canvas.setFillColor(HexColor("#f39c12"))
    pdf_canvas.rect(0, 40, width, 10, fill=1, stroke=0)

    # Başlık
    pdf_canvas.setFillColor(HexColor("#ffffff"))
    pdf_canvas.setFont("Arial-Bold", 28)
    pdf_canvas.drawCentredString(width / 2, height - 95, "STAJ TAMAMLAMA SERTİFİKASI")

    # İçerik kutusu
    pdf_canvas.setFillColor(HexColor("#f8f9fa"))
    pdf_canvas.roundRect(60, height - 480, width - 120, 290, 10, fill=1, stroke=0)

    # İçerik başlığı
    pdf_canvas.setFillColor(HexColor("#6b5b95"))
    pdf_canvas.setFont("Arial-Bold", 13)
    pdf_canvas.drawString(80, height - 195, "STAJYER BİLGİLERİ")

    # Yatay çizgi
    pdf_canvas.setStrokeColor(HexColor("#6b5b95"))
    pdf_canvas.setLineWidth(1)
    pdf_canvas.line(80, height - 205, width - 80, height - 205)

    # Bilgiler
    pdf_canvas.setFillColor(HexColor("#333333"))
    pdf_canvas.setFont("Arial-Bold", 11)
    pdf_canvas.drawString(80, height - 235, "Ad Soyad:")
    pdf_canvas.drawString(80, height - 265, "Öğrenci No:")
    pdf_canvas.drawString(80, height - 295, "Üniversite:")
    pdf_canvas.drawString(80, height - 325, "Şirket:")
    pdf_canvas.drawString(80, height - 355, "Staj Tarihleri:")
    pdf_canvas.drawString(80, height - 385, "Toplam Çalışma:")
    pdf_canvas.drawString(80, height - 415, "Tamamlanma:")

    pdf_canvas.setFont("Arial", 11)
    pdf_canvas.drawString(220, height - 235, stajyer.full_name)
    pdf_canvas.drawString(220, height - 265, stajyer.student_id)
    pdf_canvas.drawString(220, height - 295, stajyer.university)

    company_name = internships[0].company.name if internships else "-"
    start = internships[0].start_date.strftime("%d.%m.%Y") if internships and internships[0].start_date else "-"
    end = internships[0].end_date.strftime("%d.%m.%Y") if internships and internships[0].end_date else "-"

    pdf_canvas.drawString(220, height - 325, company_name)
    pdf_canvas.drawString(220, height - 355, f"{start} - {end}")
    pdf_canvas.drawString(220, height - 385, f"{total_hours} saat")
    pdf_canvas.drawString(220, height - 415, completion_date.strftime("%d.%m.%Y"))

    # İmza alanı
    pdf_canvas.setStrokeColor(HexColor("#6b5b95"))
    pdf_canvas.setLineWidth(1)
    pdf_canvas.line(100, height - 560, 280, height - 560)
    pdf_canvas.line(width - 280, height - 560, width - 100, height - 560)
    pdf_canvas.setFillColor(HexColor("#666666"))
    pdf_canvas.setFont("Arial", 10)
    pdf_canvas.drawCentredString(190, height - 575, "Şirket Yetkilisi")
    pdf_canvas.drawCentredString(width - 190, height - 575, "Akademisyen")

    # Alt metin
    pdf_canvas.setFillColor(HexColor("#666666"))
    pdf_canvas.setFont("Arial", 10)
    pdf_canvas.drawCentredString(width / 2, height - 610, "Bu belge staj programının başarıyla tamamlandığını doğrular.")

    pdf_canvas.showPage()
    pdf_canvas.save()
    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"internship_certificate_{stajyer.id}.pdf",
        mimetype="application/pdf",
    )


# ===== ADMIN =====

@admin_bp.route("/dashboard", methods=["GET"])
@login_required
@admin_required
def admin_dashboard():
    total_users = User.query.count()
    total_stajyers = Stajyer.query.count()
    total_companies = Company.query.count()
    total_activities = DailyActivity.query.count()

    pending_count = DailyActivity.query.filter_by(status="pending").count()
    approved_count = DailyActivity.query.filter_by(status="approved").count()
    rejected_count = DailyActivity.query.filter_by(status="rejected").count()

    # DÜZELTME 5: stajyers/companies listesi ve doğru değişken adları eklendi
    stajyers = Stajyer.query.order_by(Stajyer.id.asc()).all()
    companies = Company.query.order_by(Company.id.asc()).all()
    internships = Internship.query.order_by(Internship.id.asc()).all()

    # Her stajyer icin aktivite istatistikleri
    stajyer_stats = []
    for internship in internships:
        internship_ids = [internship.id]
        total = DailyActivity.query.filter(DailyActivity.internship_id.in_(internship_ids)).count()
        approved = DailyActivity.query.filter(DailyActivity.internship_id.in_(internship_ids), DailyActivity.status == "approved").count()
        rejected = DailyActivity.query.filter(DailyActivity.internship_id.in_(internship_ids), DailyActivity.status == "rejected").count()
        pending = DailyActivity.query.filter(DailyActivity.internship_id.in_(internship_ids), DailyActivity.status == "pending").count()
        stajyer_stats.append({
            "stajyer_adi": internship.stajyer.full_name,
            "sirket_adi": internship.company.name,
            "total": total,
            "approved": approved,
            "rejected": rejected,
            "pending": pending,
            "durum": internship.status,
            "internship_id": internship.id,
            "stajyer_id": internship.stajyer_id,
        })

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_stajyers=total_stajyers,
        total_companies=total_companies,
        total_activities=total_activities,
        stajyers=stajyers,
        companies=companies,
        internships=internships,
        stajyer_stats=stajyer_stats,
    )


@admin_bp.route("/stajyers", methods=["GET"])
@login_required
@admin_required
def admin_stajyers():
    stajyers = Stajyer.query.order_by(Stajyer.id.asc()).all()
    return render_template("admin/intern.html", stajyers=stajyers)


@admin_bp.route("/companies", methods=["GET"])
@login_required
@admin_required
def admin_companies():
    companies = Company.query.order_by(Company.id.asc()).all()
    return render_template("admin/companies.html", companies=companies)


@admin_bp.route("/activities", methods=["GET"])
@login_required
@admin_required
def admin_activities():
    stajyer_id = request.args.get("stajyer_id", type=int)
    status = request.args.get("status", "")
    query = DailyActivity.query.join(Internship, DailyActivity.internship_id == Internship.id)
    secili_stajyer = None
    secili_stajyer_id = None
    if stajyer_id:
        stajyer_obj = Stajyer.query.get(stajyer_id)
        if stajyer_obj:
            internship_ids = [i.id for i in Internship.query.filter_by(stajyer_id=stajyer_id).all()]
            query = query.filter(DailyActivity.internship_id.in_(internship_ids))
            secili_stajyer = stajyer_obj.full_name
            secili_stajyer_id = stajyer_id
            internship_obj = Internship.query.filter_by(stajyer_id=stajyer_id).first()
            secili_sirket = internship_obj.company.name if internship_obj else ""
    if status:
        query = query.filter(DailyActivity.status == status)
    activities = query.order_by(DailyActivity.date.desc()).all()
    stajyers = Stajyer.query.order_by(Stajyer.id.asc()).all()
    secili_sirket = locals().get("secili_sirket", "")
    
    # Devam kayitlari
    attendances = []
    evaluations = []
    if stajyer_id:
        internship_ids = [i.id for i in Internship.query.filter_by(stajyer_id=stajyer_id).all()]
        attendances = Attendance.query.filter(Attendance.internship_id.in_(internship_ids)).order_by(Attendance.date.desc()).all()
        from app.models import EvaluationLetter
        evaluations = EvaluationLetter.query.filter(EvaluationLetter.internship_id.in_(internship_ids)).order_by(EvaluationLetter.created_at.desc()).all()

    return render_template("admin/activities.html", activities=activities, stajyers=stajyers, secili_stajyer=secili_stajyer, secili_stajyer_id=secili_stajyer_id, secili_status=status, secili_sirket=secili_sirket, attendances=attendances, evaluations=evaluations)


@admin_bp.route("/activity/<int:activity_id>/approve", methods=["POST"])
@login_required
@admin_required
def admin_approve_activity(activity_id):
    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Activity not found"}), 404
    activity.status = "approved"
    db.session.commit()
    return jsonify({"message": "Activity approved"}), 200


@admin_bp.route("/activity/<int:activity_id>/reject", methods=["POST"])
@login_required
@admin_required
def admin_reject_activity(activity_id):
    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Activity not found"}), 404
    activity.status = "rejected"
    db.session.commit()
    return jsonify({"message": "Activity rejected"}), 200


@admin_bp.route("/internship/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_internship():
    company_id = request.form.get("company_id", type=int)
    stajyer_id = request.form.get("stajyer_id", type=int)
    start_date = request.form.get("start_date")
    end_date = request.form.get("end_date")

    if not all([company_id, stajyer_id, start_date, end_date]):
        return redirect(url_for("admin.admin_dashboard"))

    try:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
        except ValueError:
            start = datetime.strptime(start_date, "%d.%m.%Y").date()
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            end = datetime.strptime(end_date, "%d.%m.%Y").date()
        internship = Internship(
            company_id=company_id,
            stajyer_id=stajyer_id,
            start_date=start,
            end_date=end
        )
        db.session.add(internship)
        db.session.commit()
        return redirect(url_for("admin.admin_dashboard"))
    except Exception as e:
        db.session.rollback()
        return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route("/stajyer/create", methods=["POST"])
@login_required
@admin_required
def create_stajyer():
    email = request.form.get("email")
    full_name = request.form.get("full_name")
    student_id = request.form.get("student_id")
    university = request.form.get("university")

    if User.query.filter_by(email=email).first():
        return redirect(url_for("admin.admin_dashboard"))

    try:
        user = User(
            email=email,
            password_hash=generate_password_hash("123456"),
            role="stajyer"
        )
        db.session.add(user)
        db.session.commit()

        stajyer = Stajyer(
            user_id=user.id,
            full_name=full_name,
            student_id=student_id,
            university=university
        )
        db.session.add(stajyer)
        db.session.commit()
        return redirect(url_for("admin.admin_dashboard"))
    except Exception as e:
        db.session.rollback()
        return redirect(url_for("admin.admin_dashboard"))


@auth_bp.route("/delete-account", methods=["GET", "POST"])
@login_required
def delete_account():
    if current_user.role == "admin":
        return jsonify({"error": "Admin hesabı silinemez"}), 403

    user = User.query.get(current_user.id)
    logout_user()
    db.session.delete(user)
    db.session.commit()
    return redirect(url_for("main.index"))


@company_bp.route("/profile", methods=["GET", "POST"])
@login_required
@company_required
def company_profile():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return redirect(url_for("company.company_dashboard"))

    if request.method == "POST":
        company.name = request.form.get("company_name")
        company.location = request.form.get("location")
        company.description = request.form.get("description")
        db.session.commit()
        return redirect(url_for("company.company_dashboard"))

    return render_template("company/profile.html", company=company)

@admin_bp.route("/internships", methods=["GET"])
@login_required
@admin_required
def admin_internships():
    internships = Internship.query.all()
    return render_template("admin/internships.html", internships=internships)


@admin_bp.route("/internship/<int:internship_id>/delete", methods=["GET", "POST"])
@login_required
@admin_required
def delete_internship(internship_id):
    internship = Internship.query.get(internship_id)
    if not internship:
        return redirect(url_for("admin.admin_dashboard"))
    
    from app.models import EvaluationLetter
    EvaluationLetter.query.filter_by(internship_id=internship_id).delete()
    DailyActivity.query.filter_by(internship_id=internship_id).delete()
    Attendance.query.filter_by(internship_id=internship_id).delete()
    db.session.delete(internship)
    db.session.commit()
    return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route("/internship/<int:internship_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_internship(internship_id):
    internship = Internship.query.get(internship_id)
    if not internship:
        return redirect(url_for("admin.admin_dashboard"))

    internship.stajyer_id = request.form.get("stajyer_id", type=int)
    internship.company_id = request.form.get("company_id", type=int)
    start = request.form.get("start_date")
    end = request.form.get("end_date")
    try:
        internship.start_date = datetime.strptime(start, "%Y-%m-%d")
    except ValueError:
        internship.start_date = datetime.strptime(start, "%d.%m.%Y")
    try:
        internship.end_date = datetime.strptime(end, "%Y-%m-%d")
    except ValueError:
        internship.end_date = datetime.strptime(end, "%d.%m.%Y")
    db.session.commit()
    return redirect(url_for("admin.admin_dashboard"))


@company_bp.route("/evaluation/create", methods=["GET", "POST"])
@login_required
@company_required
def create_evaluation():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not company:
        return redirect(url_for("company.company_dashboard"))

    internship_id = request.form.get("internship_id", type=int)
    evaluation_text = request.form.get("evaluation_text")
    devam_durumu = request.form.get("devam_durumu", type=int)
    is_disiplini = request.form.get("is_disiplini", type=int)
    isyeri_kurallari = request.form.get("isyeri_kurallari", type=int)
    iletisim = request.form.get("iletisim", type=int)
    kendini_gelistirme = request.form.get("kendini_gelistirme", type=int)
    sorumluluk = request.form.get("sorumluluk", type=int)
    ise_uyum = request.form.get("ise_uyum", type=int)
    genel_performans = request.form.get("genel_performans", type=int)

    kriterler = [devam_durumu, is_disiplini, isyeri_kurallari, iletisim, kendini_gelistirme, sorumluluk, ise_uyum, genel_performans]
    performance_score = round(sum(k for k in kriterler if k) / len([k for k in kriterler if k])) if any(kriterler) else 0

    if not all([internship_id, evaluation_text] + kriterler):
        return redirect(url_for("company.company_dashboard"))

    internship = Internship.query.get(internship_id)
    if not internship or internship.company_id != company.id:
        return redirect(url_for("company.company_dashboard"))

    from app.models import EvaluationLetter
    from datetime import date

    if internship.end_date and internship.end_date.date() > date.today():
        return redirect(url_for("company.company_dashboard"))

    existing = EvaluationLetter.query.filter_by(internship_id=internship_id).first()
    if existing:
        return redirect(url_for("company.company_dashboard"))

    evaluation = EvaluationLetter(
        internship_id=internship_id,
        evaluation_text=evaluation_text,
        performance_score=performance_score,
        devam_durumu=devam_durumu,
        is_disiplini=is_disiplini,
        isyeri_kurallari=isyeri_kurallari,
        iletisim=iletisim,
        kendini_gelistirme=kendini_gelistirme,
        sorumluluk=sorumluluk,
        ise_uyum=ise_uyum,
        genel_performans=genel_performans
    )
    db.session.add(evaluation)
    db.session.commit()
    return redirect(url_for("company.company_dashboard"))


@stajyer_bp.route("/attendance/create", methods=["POST"])
@login_required
@stajyer_required
def create_attendance():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return redirect(url_for("stajyer.stajyer_dashboard"))

    internship = Internship.query.filter_by(stajyer_id=stajyer.id).first()
    if not internship:
        return redirect(url_for("stajyer.stajyer_dashboard"))

    att_date = request.form.get("date")
    check_in = request.form.get("check_in")
    check_out = request.form.get("check_out")

    if not all([att_date, check_in, check_out]):
        return redirect(url_for("stajyer.stajyer_dashboard"))

    try:
        try:
            att_date_parsed = datetime.strptime(att_date, "%Y-%m-%d").date()
        except ValueError:
            att_date_parsed = datetime.strptime(att_date, "%d.%m.%Y").date()

        from datetime import time as dtime
        try:
            ci = dtime.fromisoformat(check_in)
            co = dtime.fromisoformat(check_out)
        except ValueError:
            h, m = check_in.split(":")
            ci = dtime(int(h), int(m))
            h, m = check_out.split(":")
            co = dtime(int(h), int(m))

        hours = (co.hour * 60 + co.minute - ci.hour * 60 - ci.minute) / 60

        attendance = Attendance(
            internship_id=internship.id,
            date=att_date_parsed,
            attended=True,
            check_in=ci,
            check_out=co,
            hours_worked=round(hours, 2),
            status="pending"
        )
        db.session.add(attendance)
        db.session.commit()
    except Exception as e:
        db.session.rollback()

    return redirect(url_for("stajyer.stajyer_dashboard"))


@company_bp.route("/attendance/<int:attendance_id>/approve", methods=["POST"])
@login_required
@company_required
def approve_attendance(attendance_id):
    attendance = Attendance.query.get(attendance_id)
    if not attendance:
        return redirect(url_for("company.company_dashboard"))
    attendance.status = "approved"
    db.session.commit()
    return redirect(url_for("company.company_dashboard"))


@company_bp.route("/attendance/<int:attendance_id>/reject", methods=["POST"])
@login_required
@company_required
def reject_attendance(attendance_id):
    attendance = Attendance.query.get(attendance_id)
    if not attendance:
        return redirect(url_for("company.company_dashboard"))
    attendance.status = "rejected"
    db.session.commit()
    return redirect(url_for("company.company_dashboard"))


@admin_bp.route("/stajyer/<int:stajyer_id>/report", methods=["GET"])
@login_required
@admin_required
def stajyer_report(stajyer_id):
    from app.models import EvaluationLetter
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from io import BytesIO

    pdfmetrics.registerFont(TTFont("Arial", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"))
    pdfmetrics.registerFont(TTFont("Arial-Bold", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"))

    stajyer = Stajyer.query.get(stajyer_id)
    if not stajyer:
        return redirect(url_for("admin.admin_dashboard"))

    internship = Internship.query.filter_by(stajyer_id=stajyer_id).first()
    activities = []
    attendances = []
    evaluation = None

    if internship:
        activities = DailyActivity.query.filter_by(internship_id=internship.id).order_by(DailyActivity.date.asc()).all()
        attendances = Attendance.query.filter_by(internship_id=internship.id).order_by(Attendance.date.asc()).all()
        evaluation = EvaluationLetter.query.filter_by(internship_id=internship.id).first()

    pdf_buffer = BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=letter)
    width, height = letter

    def new_page():
        c.showPage()
        # Üst bant
        c.setFillColor(HexColor("#6b5b95"))
        c.rect(0, height - 50, width, 50, fill=1, stroke=0)
        c.setFillColor(HexColor("#ffffff"))
        c.setFont("Arial-Bold", 12)
        c.drawString(20, height - 32, f"Staj Raporu - {stajyer.full_name}")
        return height - 70

    # İlk sayfa başlığı
    c.setFillColor(HexColor("#6b5b95"))
    c.rect(0, height - 80, width, 80, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Arial-Bold", 22)
    c.drawCentredString(width / 2, height - 52, "STAJ RAPORU")

    y = height - 110

    # Stajyer bilgileri
    c.setFillColor(HexColor("#6b5b95"))
    c.setFont("Arial-Bold", 13)
    c.drawString(40, y, "STAJYER BİLGİLERİ")
    c.setStrokeColor(HexColor("#6b5b95"))
    c.line(40, y - 5, width - 40, y - 5)
    y -= 25

    c.setFillColor(HexColor("#333333"))
    c.setFont("Arial-Bold", 10)
    infos = [
        ("Ad Soyad:", stajyer.full_name),
        ("Öğrenci No:", stajyer.student_id),
        ("Üniversite:", stajyer.university),
    ]
    if internship:
        infos += [
            ("Şirket:", internship.company.name),
            ("Başlangıç:", internship.start_date.strftime("%d.%m.%Y") if internship.start_date else "-"),
            ("Bitiş:", internship.end_date.strftime("%d.%m.%Y") if internship.end_date else "-"),
        ]
    for label, value in infos:
        c.setFont("Arial-Bold", 10)
        c.drawString(40, y, label)
        c.setFont("Arial", 10)
        c.drawString(180, y, str(value))
        y -= 18
    y -= 10

    # Aktiviteler
    c.setFillColor(HexColor("#6b5b95"))
    c.setFont("Arial-Bold", 13)
    c.drawString(40, y, "AKTİVİTELER")
    c.line(40, y - 5, width - 40, y - 5)
    y -= 20

    c.setFillColor(HexColor("#f8f9fa"))
    c.rect(40, y - 5, width - 80, 18, fill=1, stroke=0)
    c.setFillColor(HexColor("#333333"))
    c.setFont("Arial-Bold", 9)
    c.drawString(45, y, "Tarih")
    c.drawString(120, y, "Açıklama")
    c.drawString(400, y, "Durum")
    y -= 20

    for act in activities:
        if y < 60:
            y = new_page()
        c.setFont("Arial", 9)
        c.setFillColor(HexColor("#333333"))
        c.drawString(45, y, act.date.strftime("%d.%m.%Y") if act.date else "-")
        desc = act.activity_description[:45] + "..." if len(act.activity_description) > 45 else act.activity_description
        c.drawString(120, y, desc)
        durum = "Onaylandı" if act.status == "approved" else ("Reddedildi" if act.status == "rejected" else "Beklemede")
        c.drawString(400, y, durum)
        y -= 16

    y -= 10

    # Devam kayıtları
    if y < 100:
        y = new_page()
    c.setFillColor(HexColor("#6b5b95"))
    c.setFont("Arial-Bold", 13)
    c.drawString(40, y, "DEVAM KAYITLARI")
    c.line(40, y - 5, width - 40, y - 5)
    y -= 20

    c.setFillColor(HexColor("#f8f9fa"))
    c.rect(40, y - 5, width - 80, 18, fill=1, stroke=0)
    c.setFillColor(HexColor("#333333"))
    c.setFont("Arial-Bold", 9)
    c.drawString(45, y, "Tarih")
    c.drawString(150, y, "Giriş")
    c.drawString(230, y, "Çıkış")
    c.drawString(310, y, "Toplam Saat")
    c.drawString(400, y, "Durum")
    y -= 20

    for att in attendances:
        if y < 60:
            y = new_page()
        c.setFont("Arial", 9)
        c.setFillColor(HexColor("#333333"))
        c.drawString(45, y, att.date.strftime("%d.%m.%Y") if att.date else "-")
        c.drawString(150, y, att.check_in.strftime("%H:%M") if att.check_in else "-")
        c.drawString(230, y, att.check_out.strftime("%H:%M") if att.check_out else "-")
        c.drawString(310, y, str(att.hours_worked) if att.hours_worked else "-")
        durum = "Onaylandı" if att.status == "approved" else ("Reddedildi" if att.status == "rejected" else "Beklemede")
        c.drawString(400, y, durum)
        y -= 16

    y -= 10

    # Değerlendirme
    if y < 100:
        y = new_page()
    c.setFillColor(HexColor("#6b5b95"))
    c.setFont("Arial-Bold", 13)
    c.drawString(40, y, "ŞİRKET DEĞERLENDİRMESİ")
    y -= 30

    if evaluation:
        # Performans puani - yildizlarla
        kriterler = [
            ("Devam Durumu", evaluation.devam_durumu),
            ("İş Disiplini", evaluation.is_disiplini),
            ("İşyeri Kurallarına Uyma", evaluation.isyeri_kurallari),
            ("Arkadaşlarla İletişim", evaluation.iletisim),
            ("Kendini Geliştirme", evaluation.kendini_gelistirme),
            ("Sorumluluk Alma", evaluation.sorumluluk),
            ("İşe Uyum Yeteneği", evaluation.ise_uyum),
            ("Genel Performans", evaluation.genel_performans),
        ]

        # Kriter tablosu
        box_height = (len(kriterler) * 18) + 80
        c.setFillColor(HexColor("#f8f9fa"))
        c.rect(40, y - box_height + 15, width - 80, box_height, fill=1, stroke=0)
        c.setStrokeColor(HexColor("#dddddd"))
        c.setLineWidth(0.5)
        c.rect(40, y - box_height + 15, width - 80, box_height, fill=0, stroke=1)

        c.setFillColor(HexColor("#6b5b95"))
        c.setFont("Arial-Bold", 9)
        c.drawString(55, y + 5, "Kriter")
        c.drawString(450, y + 5, "Puan")
        y -= 20

        for kriter, puan in kriterler:
            if y < 60:
                y = new_page()
            c.setFillColor(HexColor("#333333"))
            c.setFont("Arial", 9)
            c.drawString(55, y, kriter)
            c.drawString(450, y, f"{puan}/5" if puan else "-")
            y -= 18

        y -= 5

        c.setFont("Arial-Bold", 10)
        c.setFillColor(HexColor("#333333"))
        c.drawString(55, y, "Degerlendirme:")
        y -= 16
        c.setFont("Arial", 10)
        text = evaluation.evaluation_text
        words = text.split()
        line = ""
        for word in words:
            if len(line + word) > 85:
                c.drawString(55, y, line)
                y -= 16
                line = word + " "
                if y < 60:
                    y = new_page()
            else:
                line += word + " "
        if line:
            c.drawString(55, y, line)
    else:
        c.setFillColor(HexColor("#f8f9fa"))
        c.roundRect(40, y - 30, width - 80, 40, 8, fill=1, stroke=0)
        c.setFont("Arial", 10)
        c.setFillColor(HexColor("#666666"))
        c.drawString(55, y - 12, "Henüz değerlendirme yapılmamıştır.")

    c.save()
    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"staj_raporu_{stajyer.full_name.replace(' ', '_')}.pdf",
        mimetype="application/pdf",
    )
