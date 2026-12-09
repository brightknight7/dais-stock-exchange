
# Stock Exchange Application

Welcome to the Stock Exchange Application! This application allows users to manage their stocks and investments effortlessly.

## Author

- Sanyu Pipalia


## Prerequisites

Before running the application, ensure you have the following installed:

- Python
- pip (Python package installer)
## Installation

Install Dependencies\
Open your terminal and navigate to the project directory. Then run the following command to install the necessary libraries:

```bash
pip install -r requirements.txt
```
    
Set a Secret Key (optional) \
Flask uses a secret key to sign login sessions. Set your own so logins survive restarts:

```bash
export SECRET_KEY="some-long-random-string"
```

Run the Application \
Start the application by executing:

```bash
python app.py
```

You will recieve a link in the terminal which you must then open in a browser.

WARNING: This will delete all your history!\
If you want to clear all your past portfolio holdings and start from scratch, run:

```bash
python clear_db.py
```
Note: This action cannot be undone, so use it with caution!



## Features

- User-Friendly Authentication: Simple login and signup process.
- Real-Time Stock Quotes: Access stock quotes for US companies.
- Portfolio Management: Easily view and manage your investments.
- Leaderboard: Stay updated with a live leaderboard of top investors.