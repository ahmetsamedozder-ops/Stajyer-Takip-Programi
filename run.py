from app import create_app, db

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        
        from app.models import User
        from werkzeug.security import generate_password_hash
        if not User.query.filter_by(role="admin").first():
            admin = User(
                email="admin@gmail.com",
                password_hash=generate_password_hash("123456"),
                role="admin"
            )
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin oluşturuldu: admin@gmail.com / 123456")
    
    app.run(debug=True, port=8000)
    