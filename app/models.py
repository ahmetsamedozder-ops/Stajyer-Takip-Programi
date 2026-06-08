from flask_login import UserMixin
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint

db = SQLAlchemy()


class User(UserMixin, db.Model):  
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('stajyer', 'company', 'admin')",
            name="ck_users_role_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def set_password(self, password):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, password)

    company = db.relationship(
        "Company",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    stajyer = db.relationship(
        "Stajyer",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Company(db.Model):
    __tablename__ = "companies"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    name = db.Column(db.String(255), nullable=False)
    location = db.Column(db.String(255))
    description = db.Column(db.Text)

    user = db.relationship("User", back_populates="company")
    internships = db.relationship(
        "Internship",
        back_populates="company",
        cascade="all, delete-orphan",
    )


class Stajyer(db.Model):
    __tablename__ = "stajyers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    full_name = db.Column(db.String(255), nullable=False)
    student_id = db.Column(db.String(100), nullable=False)
    university = db.Column(db.String(255), nullable=False)

    user = db.relationship("User", back_populates="stajyer")
    internships = db.relationship(
        "Internship",
        back_populates="stajyer",
        cascade="all, delete-orphan",
    )


class Internship(db.Model):
    __tablename__ = "internships"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'completed')",
            name="ck_internships_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    stajyer_id = db.Column(
        db.Integer,
        db.ForeignKey("stajyers.id", ondelete="CASCADE"),
        nullable=False,
    )
    company_id = db.Column(
        db.Integer,
        db.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    start_date = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime)
    status = db.Column(db.String(20), nullable=False, default="active")

    stajyer = db.relationship("Stajyer", back_populates="internships")
    company = db.relationship("Company", back_populates="internships")
    daily_activities = db.relationship(
        "DailyActivity",
        back_populates="internship",
        cascade="all, delete-orphan",
    )
    attendances = db.relationship(
        "Attendance",
        back_populates="internship",
        cascade="all, delete-orphan",
    )


class DailyActivity(db.Model):
    __tablename__ = "daily_activities"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_daily_activities_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    internship_id = db.Column(
        db.Integer,
        db.ForeignKey("internships.id", ondelete="CASCADE"),
        nullable=False,
    )
    date = db.Column(db.Date, nullable=False)
    activity_description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    company_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    internship = db.relationship("Internship", back_populates="daily_activities")


class EvaluationLetter(db.Model):
    __tablename__ = "evaluation_letters"

    id = db.Column(db.Integer, primary_key=True)
    internship_id = db.Column(db.Integer, db.ForeignKey("internships.id", ondelete="CASCADE"), nullable=False)
    evaluation_text = db.Column(db.Text, nullable=False)
    performance_score = db.Column(db.Integer, nullable=False)
    devam_durumu = db.Column(db.Integer, nullable=True)
    is_disiplini = db.Column(db.Integer, nullable=True)
    isyeri_kurallari = db.Column(db.Integer, nullable=True)
    iletisim = db.Column(db.Integer, nullable=True)
    kendini_gelistirme = db.Column(db.Integer, nullable=True)
    sorumluluk = db.Column(db.Integer, nullable=True)
    ise_uyum = db.Column(db.Integer, nullable=True)
    genel_performans = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    internship = db.relationship("Internship", backref="evaluations")


class Attendance(db.Model):
    __tablename__ = "attendances"

    id = db.Column(db.Integer, primary_key=True)
    internship_id = db.Column(
        db.Integer,
        db.ForeignKey("internships.id", ondelete="CASCADE"),
        nullable=False,
    )
    date = db.Column(db.Date, nullable=False)
    attended = db.Column(db.Boolean, nullable=False, default=False)
    check_in = db.Column(db.Time, nullable=True)
    check_out = db.Column(db.Time, nullable=True)
    hours_worked = db.Column(db.Float)
    notes = db.Column(db.String(500))
    status = db.Column(db.String(20), nullable=False, default="pending")

    internship = db.relationship("Internship", back_populates="attendances")
