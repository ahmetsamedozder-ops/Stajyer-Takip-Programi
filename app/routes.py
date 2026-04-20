from flask import render_template
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from app.models import Attendance, Company, DailyActivity, Internship, Stajyer, User, db
from datetime import datetime, date

main_bp = Blueprint("main", __name__)
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
company_bp = Blueprint("company", __name__, url_prefix="/company")
stajyer_bp = Blueprint("stajyer", __name__, url_prefix="/stajyer")
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def stajyer_required(f):
    from functools import wraps

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "stajyer":
            return jsonify({"error": "Unauthorized"}), 403
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    from functools import wraps

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            return jsonify({"error": "Unauthorized"}), 403
        return f(*args, **kwargs)

    return decorated_function



@main_bp.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@main_bp.route("/health")
def health():
    return jsonify({"status": "ok"})


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("auth/register.html")
    
    data = request.get_json() or {}
    
    email = data.get("email")
    password = data.get("password")
    role = data.get("role")

    if not email or not password or not role:
        return jsonify({"error": "Missing required fields"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409

    user = User(email=email, password_hash=generate_password_hash(password), role=role)
    
    db.session.add(user)
    db.session.commit()

    return jsonify({"message": "User registered successfully"}), 201

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth/login.html")
    
    data = request.get_json() or {}
    
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Missing email or password"}), 400

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password"}), 401

    login_user(user)
   
    return jsonify({"message": "Logged in successfully", "user_id": user.id}), 200


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Logged out successfully"}), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def get_current_user():
    return (
        jsonify(
            {"id": current_user.id, "email": current_user.email, "role": current_user.role}
        ),
        200,
    )


def company_required(f):
    from functools import wraps

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "company":
            return jsonify({"error": "Unauthorized"}), 403
        return f(*args, **kwargs)

    return decorated_function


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

    return render_template(
        "company/dashboard.html",
        company=company,
        pending_activities=pending_activities,
        pending_count=len(pending_activities),
        total_activities=total_activities,
        approved_activities=approved_activities,
        rejected_activities=rejected_activities,
    )

@company_bp.route("/activities", methods=["GET"])
@login_required
@company_required
def company_activities():
    return render_template("company/activities.html")

@company_bp.route("/attendance", methods=["GET"])
@login_required
@company_required
def company_attendance():
    return render_template("company/attendance.html")

@stajyer_bp.route("/dashboard", methods=["GET"])
@login_required
@stajyer_required
def stajyer_dashboard():
    stajyer = Stajyer.query.filter_by(user_id=current_user.id).first()
    if not stajyer:
        return jsonify({"error": "Stajyer not found"}), 404

    internships = Internship.query.filter_by(stajyer_id=stajyer.id).all()
    internship_ids = [internship.id for internship in internships]

    attendances = Attendance.query.filter(Attendance.internship_id.in_(internship_ids)).all()
    approved_activities = DailyActivity.query.filter(
        DailyActivity.internship_id.in_(internship_ids),
        DailyActivity.status == "approved",
    ).all()

    total_days = len([attendance for attendance in attendances if attendance.attended])
    total_hours = sum([attendance.hours_worked or 0 for attendance in attendances])

    return render_template(
        "intern/dashboard.html",
        stajyer=stajyer,
        internships=internships,
        total_internships=len(internships),
        total_days=total_days,
        total_hours=total_hours,
        approved_activities=len(approved_activities),
    )

@stajyer_bp.route("/activities", methods=["GET"])
@login_required
@stajyer_required
def stajyer_activities():
    return render_template("intern/activities.html")

@stajyer_bp.route("/attendance", methods=["GET"])
@login_required
@stajyer_required
def stajyer_attendance():
    return render_template("intern/attendance.html")

@admin_bp.route("/dashboard", methods=["GET"])
@login_required
@admin_required
def admin_dashboard():
    return render_template("admin/dashboard.html")

@admin_bp.route("/stajyers", methods=["GET"])
@login_required
@admin_required
def admin_stajyers():
    return render_template("admin/intern.html")

@admin_bp.route("/companies", methods=["GET"])
@login_required
@admin_required
def admin_companies():
    return render_template("admin/companies.html")

@admin_bp.route("/activities", methods=["GET"])
@login_required
@admin_required
def admin_activities():
    return render_template("admin/activities.html")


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

    return (
        jsonify(
            {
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
            }
        ),
        200,
    )


@company_bp.route("/activity/<int:activity_id>/approve", methods=["POST"])
@login_required
@company_required
def approve_activity(activity_id):
    data = request.get_json() or {}
    notes = data.get("notes", "")

    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Activity not found"}), 404

    company = Company.query.filter_by(user_id=current_user.id).first()
    if activity.internship.company_id != company.id:
        return jsonify({"error": "Unauthorized"}), 403

    activity.status = "approved"
    activity.company_notes = notes
    db.session.commit()

    return jsonify({"message": "Activity approved"}), 200


@company_bp.route("/activity/<int:activity_id>/reject", methods=["POST"])
@login_required
@company_required
def reject_activity(activity_id):
    data = request.get_json() or {}
    reason = data.get("reason", "")

    activity = DailyActivity.query.get(activity_id)
    if not activity:
        return jsonify({"error": "Activity not found"}), 404

    company = Company.query.filter_by(user_id=current_user.id).first()
    if activity.internship.company_id != company.id:
        return jsonify({"error": "Unauthorized"}), 403

    activity.status = "rejected"
    activity.company_notes = reason
    db.session.commit()

    return jsonify({"message": "Activity rejected"}), 200


@company_bp.route("/attendance/create", methods=["POST"])
@login_required
@company_required
def create_attendance():
    data = request.get_json() or {}

    internship_id = data.get("internship_id")
    att_date = data.get("date")
    attended = data.get("attended", False)
    hours = data.get("hours_worked", 0)
    notes = data.get("notes", "")

    if not internship_id or not att_date:
        return jsonify({"error": "Missing required fields"}), 400

    internship = Internship.query.get(internship_id)
    company = Company.query.filter_by(user_id=current_user.id).first()
    if not internship or internship.company_id != company.id:
        return jsonify({"error": "Unauthorized"}), 403

    attendance = Attendance(
        internship_id=internship_id,
        date=datetime.fromisoformat(att_date).date(),
        attended=attended,
        hours_worked=hours,
        notes=notes,
    )

    db.session.add(attendance)
    db.session.commit()

    return jsonify({"message": "Attendance recorded"}), 201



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