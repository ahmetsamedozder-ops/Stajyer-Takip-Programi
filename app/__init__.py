from flask import Flask
from flask_login import LoginManager
from flask_migrate import Migrate

from config import Config
from app.models import db, User

migrate = Migrate()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    @app.before_request
    def make_session_permanent():
        from flask import session
        session.permanent = True
    migrate.init_app(app, db)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from app.routes import main_bp, auth_bp, company_bp, stajyer_bp, admin_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(company_bp)
    app.register_blueprint(stajyer_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()

    return app
