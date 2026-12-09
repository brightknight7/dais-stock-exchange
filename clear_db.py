from app import app, db, User, Stock

# Create an application context
with app.app_context():
    # Clear all data in the User and Stock tables
    db.session.query(User).delete()  # Clear User table
    db.session.query(Stock).delete()  # Clear Stock table
    db.session.commit()  # Commit the changes

print("All user and stock data cleared.")
