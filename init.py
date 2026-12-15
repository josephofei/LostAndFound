from app import app
from migrate import initialize

if __name__ == "__main__":
    with app.app_context():
        initialize()
        print("Database ready")
