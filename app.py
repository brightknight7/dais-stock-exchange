# Importing all the necessary modules
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user,
)
import yfinance as yf
from datetime import datetime, timedelta, timezone
import os
import secrets


app = Flask(__name__)
# Secret key comes from the SECRET_KEY environment variable (never hardcode it).
# If it is not set, a random key is used, which logs everyone out on restart.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
db = SQLAlchemy(app)

# Set up Login Manager
login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)


# User database
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(128), nullable=False)
    cash = db.Column(db.Float, default=10000)
    stocks = db.relationship("Stock", backref="owner")
    weekly_start_net_worth = db.Column(db.Float, default=10000)
    weekly_start_timestamp = db.Column(db.DateTime, default=datetime.utcnow)


# Stock database
class Stock(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(10), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Initialize the database
def init_db():
    db.create_all()


# Home page
@app.route("/")
def index():
    init_db()
    return render_template("index.html")


# Signup route
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        # Check if username already exists
        if User.query.filter_by(username=username).first():
            flash("Oops! That username is already taken. Try another one!", "danger")
            return redirect(url_for("signup"))

        new_user = User(username=username, password=password)  # Store password
        db.session.add(new_user)
        db.session.commit()
        flash(
            "Welcome aboard! Registration successful! Now, let’s get you logged in.",
            "success",
        )
        return redirect(url_for("login"))

    return render_template("signup.html")


# Login route
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()

        if user and user.password == password:  # Check username and password
            login_user(user)
            flash("Login successful! Let the trading begin!", "success")
            return redirect(url_for("index"))
        flash("Invalid username or password. Try again, Sherlock!", "danger")

    return render_template("login.html")


# Logout route
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out. Come back soon!", "info")
    return redirect(url_for("index"))


# Quote allows the user to get stock price from Yahoo Finance API using yfinance.
@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    if request.method == "POST":
        symbol = request.form["symbol"].upper().strip()

        # Main logic to get stock price
        try:
            stock = yf.Ticker(symbol)  # Get stock info including price and name
            info = stock.info
            company_name_full = info.get("longName")
            price = get_stock_price(symbol)

            # Check if stock exists
            if not company_name_full or price is None:
                flash(
                    "Error 404: Stock not found! Try searching for something else.",
                    "danger",
                )
                return render_template("quote.html")

            message = f"A share of {symbol} ({company_name_full}) costs ${price:.2f}"
            return render_template("quote.html", message=message)

        except Exception:
            flash(
                "Market Crash Alert: Couldn’t fetch the stock info! Try again later!",
                "danger",
            )
            return render_template("quote.html")

    return render_template("quote.html")


# Buy stocks
@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    if request.method == "POST":
        # Check if user is logged in
        if not current_user.is_authenticated:
            flash("Please log in to buy stocks.", "warning")
            return redirect(url_for("login"))

        symbol = request.form["symbol"].upper().strip()
        quantity = request.form["quantity"].strip()

        if not quantity.isdigit() or int(quantity) <= 0:
            flash("Quantity must be a positive integer!", "danger")
            return render_template("buy.html")

        quantity = int(quantity)
        price = get_stock_price(symbol)

        if price is not None:
            user = current_user
            total_cost = price * quantity

            # Check if user has enough cash
            if user.cash >= total_cost:
                user.cash -= total_cost
                stock = Stock.query.filter_by(symbol=symbol, owner=user).first()
                # Add or update stock quantity depending on whether it already exists
                if stock:
                    stock.quantity += quantity
                else:
                    new_stock = Stock(symbol=symbol, quantity=quantity, owner=user)
                    db.session.add(new_stock)
                db.session.commit()
                flash(
                    f"You bought {quantity} shares of {symbol} for ${total_cost:.2f}!",
                    "success",
                )
                return redirect(url_for("portfolio"))
            else:
                flash(
                    "Insufficient funds! It’s like trying to buy a Ferrari with pocket change!",
                    "danger",
                )
        else:
            flash(
                "Error 404: Price not found! Are you sure that’s a real stock?",
                "danger",
            )

    return render_template("buy.html")


# Sell stocks
@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    if request.method == "POST":
        # Check if user is logged in
        if not current_user.is_authenticated:
            flash("Please log in to sell stocks.", "warning")
            return redirect(url_for("login"))

        symbol = request.form["symbol"].upper().strip()
        quantity = request.form["quantity"].strip()

        if not quantity.isdigit() or int(quantity) <= 0:
            flash("Quantity must be a positive integer!", "danger")
            return render_template("sell.html")

        quantity = int(quantity)
        stock = Stock.query.filter_by(symbol=symbol, owner=current_user).first()
        # Check if user has enough shares to sell
        if stock and stock.quantity >= quantity:
            price = get_stock_price(symbol)
            if price:
                total_earnings = price * quantity
                user = current_user
                user.cash += total_earnings
                stock.quantity -= quantity
                if stock.quantity == 0:
                    db.session.delete(stock)
                db.session.commit()
                flash(
                    f"You sold {quantity} shares of {symbol} for ${total_earnings:.2f}.",
                    "success",
                )
                return redirect(url_for("portfolio"))
            else:
                flash("Error 404: Could not fetch price!", "danger")
        else:
            flash("Not enough shares to sell! Are you trying to sell air?", "danger")

    return render_template("sell.html")


# User portfolio to view their stocks, cash, and net worth
@app.route("/portfolio")
@login_required
def portfolio():
    user = current_user
    stocks = Stock.query.filter_by(user_id=user.id).all()

    total_stock_value = 0
    stock_data = []

    # Making a table of stocks with current and total value
    for stock in stocks:
        price = get_stock_price(stock.symbol)
        if price:
            current_value = price
            total_value = price * stock.quantity
            stock_data.append(
                {
                    "symbol": stock.symbol,
                    "quantity": stock.quantity,
                    "current_value": current_value,
                    "total_value": total_value,
                }
            )
            total_stock_value += total_value

    net_worth = user.cash + total_stock_value
    return render_template(
        "portfolio.html",
        stock_data=stock_data,
        cash=f"{user.cash:.2f}",
        net_worth=f"{net_worth:.2f}",
    )


# Get stock price from Yahoo Finance API using yfinance
def get_stock_price(symbol):
    try:
        stock = yf.Ticker(symbol)
        data = stock.history(period="1d")
        price = data["Close"].iloc[-1]
        return round(price, 2)
    except Exception:
        return None


# List of top 50 companies and their symbols
@app.route("/top_companies")
def top_companies():
    companies = [
        ("Apple Inc.", "AAPL"),
        ("Microsoft Corporation", "MSFT"),
        ("Amazon.com, Inc.", "AMZN"),
        ("Alphabet Inc. (Google)", "GOOGL"),
        ("Meta Platforms, Inc. (Facebook)", "META"),
        ("Tesla, Inc.", "TSLA"),
        ("Berkshire Hathaway Inc.", "BRK-B"),
        ("NVIDIA Corporation", "NVDA"),
        ("Visa Inc.", "V"),
        ("Johnson & Johnson", "JNJ"),
        ("Walmart Inc.", "WMT"),
        ("UnitedHealth Group Incorporated", "UNH"),
        ("Procter & Gamble Co.", "PG"),
        ("Mastercard Incorporated", "MA"),
        ("The Home Depot, Inc.", "HD"),
        ("Pfizer Inc.", "PFE"),
        ("The Coca-Cola Company", "KO"),
        ("Chevron Corporation", "CVX"),
        ("Exxon Mobil Corporation", "XOM"),
        ("Intel Corporation", "INTC"),
        ("AbbVie Inc.", "ABBV"),
        ("Adobe Inc.", "ADBE"),
        ("Salesforce, Inc.", "CRM"),
        ("Netflix, Inc.", "NFLX"),
        ("Comcast Corporation", "CMCSA"),
        ("PepsiCo, Inc.", "PEP"),
        ("Thermo Fisher Scientific Inc.", "TMO"),
        ("Cisco Systems, Inc.", "CSCO"),
        ("ASML Holding N.V.", "ASML"),
        ("Medtronic plc", "MDT"),
        ("Nike, Inc.", "NKE"),
        ("Costco Wholesale Corporation", "COST"),
        ("Danaher Corporation", "DHR"),
        ("Bristol-Myers Squibb Company", "BMY"),
        ("Texas Instruments Incorporated", "TXN"),
        ("Goldman Sachs Group, Inc.", "GS"),
        ("Citigroup Inc.", "C"),
        ("American Tower Corporation", "AMT"),
        ("Linde plc", "LIN"),
        ("Union Pacific Corporation", "UNP"),
        ("Honeywell International Inc.", "HON"),
        ("Qualcomm Incorporated", "QCOM"),
        ("Caterpillar Inc.", "CAT"),
        ("Gilead Sciences, Inc.", "GILD"),
        ("Lockheed Martin Corporation", "LMT"),
        ("Intuit Inc.", "INTU"),
        ("3M Company", "MMM"),
        ("General Electric Company", "GE"),
        ("Starbucks Corporation", "SBUX"),
        ("Lowe's Companies, Inc.", "LOW"),
        ("Boeing Company", "BA"),
        ("Broadcom Inc.", "AVGO"),
        ("NextEra Energy, Inc.", "NEE"),
        ("eBay Inc.", "EBAY"),
        ("Salesforce.com, Inc.", "CRM"),
    ]

    # Get current prices for each company to add to table
    company_data = []
    for company in companies:
        name, symbol = company
        price = get_stock_price(symbol)
        company_data.append((name, symbol, price))

    return render_template("top_companies.html", companies=company_data)


# Leaderboard route (based on net worth)
@app.route("/leaderboard")
def leaderboard():
    users = User.query.all()
    leaderboard_data = []

    for user in users:
        total_stock_value = sum(
            get_stock_price(stock.symbol) * stock.quantity
            for stock in user.stocks
            if get_stock_price(stock.symbol)
        )
        net_worth = user.cash + total_stock_value
        leaderboard_data.append({"username": user.username, "net_worth": net_worth})

    # Sort by net worth in descending order and get top 20
    leaderboard_data = sorted(
        leaderboard_data, key=lambda x: x["net_worth"], reverse=True
    )[:20]
    return render_template("leaderboard.html", leaderboard_data=leaderboard_data)


# Function to calculate weekly earnings
def calculate_weekly_earnings(user, most_recent_sunday):
    # Calculate current net worth
    total_stock_value = sum(
        get_stock_price(stock.symbol) * stock.quantity
        for stock in user.stocks
        if get_stock_price(stock.symbol)
    )
    current_net_worth = user.cash + total_stock_value

    # Determine the starting net worth
    starting_net_worth = user.weekly_start_net_worth or 10000  # Default to $10,000 for new users

    # Calculate weekly earnings
    weekly_earnings = current_net_worth - starting_net_worth
    weekly_earnings_percentage = (weekly_earnings / starting_net_worth) * 100 if starting_net_worth > 0 else 0

    return {
        'username': user.username,
        'weekly_earnings': weekly_earnings,
        'weekly_earnings_percentage': weekly_earnings_percentage
    }

@app.route("/weekly_earnings")
def weekly_earnings():
    # Get current time in UTC with explicit debugging
    current_time = datetime.now(timezone.utc)
    most_recent_sunday = get_most_recent_sunday(current_time)

    # Get all users
    users = User.query.all()
    weekly_earnings_data = []

    for user in users:
        # Force timezone awareness
        if not hasattr(user.weekly_start_timestamp, 'tzinfo') or user.weekly_start_timestamp.tzinfo is None:
            user.weekly_start_timestamp = user.weekly_start_timestamp.replace(tzinfo=timezone.utc)

        # Check if it's a new week before resetting
        if user.weekly_start_timestamp.replace(tzinfo=timezone.utc) < most_recent_sunday:
            # Calculate the total stock value
            total_stock_value = sum(
                get_stock_price(stock.symbol) * stock.quantity
                for stock in user.stocks
                if get_stock_price(stock.symbol) is not None
            )

            # Reset weekly start net worth and timestamp
            user.weekly_start_net_worth = user.cash + total_stock_value
            user.weekly_start_timestamp = most_recent_sunday

        # Calculate earnings
        earnings_info = calculate_weekly_earnings(user, most_recent_sunday)
        weekly_earnings_data.append(earnings_info)

    # Commit changes
    db.session.commit()

    # Sort by weekly earnings (descending)
    weekly_earnings_data = sorted(
        weekly_earnings_data, 
        key=lambda x: x['weekly_earnings'], 
        reverse=True
    )[:20]  # Top 20 winners

    return render_template("weekly_earnings.html", weekly_earnings=weekly_earnings_data)

# Modify the Sunday calculation to be more explicit
def get_most_recent_sunday(current_time):
    # If today is Sunday, use today
    if current_time.weekday() == 6:
        sunday = current_time.date()
    else:
        # Otherwise, calculate the most recent Sunday
        sunday = current_time.date() - timedelta(days=current_time.weekday() + 1)

    # Create a datetime at 00:00:00 UTC for that Sunday
    sunday_datetime = datetime.combine(sunday, datetime.min.time()).replace(tzinfo=timezone.utc)

    return sunday_datetime

if __name__ == "__main__":
    app.run()
