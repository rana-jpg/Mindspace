from dotenv import load_dotenv
import os

load_dotenv()
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import mysql.connector
from textblob import TextBlob
import sqlite3
from groq import Groq
from datetime import datetime


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model="llama-3.1-8b-instant"

# ---------------- DATABASE CONNECTION ----------------
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password=os.getenv("MYSQL_PASSWORD"),
        database="mindspace"
    )


# ---------------- HOME ----------------
@app.route("/")
def home():
    return redirect(url_for("login"))


# ---------------- SIGNUP ----------------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        db = get_db_connection()
        cursor = db.cursor(buffered=True)

        cursor.execute(
            "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
            (name, email, password)
        )

        db.commit()
        cursor.close()
        db.close()

        return redirect(url_for("login"))

    return render_template("signup.html")


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        name = request.form.get("name")
        password = request.form.get("password")

        db = get_db_connection()
        cursor = db.cursor(buffered=True)

        cursor.execute(
            "SELECT * FROM users WHERE name=%s AND password=%s",
            (name, password)
        )

        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user:
            session["user_id"] = user[0]
            session["username"] = user[1]
            return redirect(url_for("dashboard"))
        else:
            return "<h3>Invalid Credentials</h3>"

    return render_template("login.html")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("dashboard.html", username=session["username"])


# ---------------- JOURNAL ----------------
@app.route("/journal", methods=["GET", "POST"])
def journal():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        content = request.form.get("content")

        blob = TextBlob(content)
        sentiment = blob.sentiment.polarity

        db = get_db_connection()
        cursor = db.cursor(buffered=True)

        cursor.execute(
            "INSERT INTO journals (user_id, content, sentiment) VALUES (%s, %s, %s)",
            (session["user_id"], content, sentiment)
        )

        db.commit()
        cursor.close()
        db.close()

        return redirect(url_for("dashboard"))

    return render_template("journal.html")


# ---------------- MY JOURNALS (NEW FEATURE ADDED) ----------------
@app.route("/my_journals")
def my_journals():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(buffered=True)

    cursor.execute(
        "SELECT content, sentiment, created_at FROM journals WHERE user_id=%s ORDER BY id DESC",
        (session["user_id"],)
    )

    rows = cursor.fetchall()

    journals = []

    for content, sentiment, created_at in rows:
        formatted_date = created_at.strftime("%d %b • %I:%M %p")
        journals.append((content, sentiment, formatted_date))

    cursor.close()
    db.close()

    return render_template("my_journals.html", journals=journals)


# ---------------- MOOD ----------------
@app.route("/mood", methods=["GET", "POST"])
def mood():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        mood_value = request.form.get("mood")

        db = get_db_connection()
        cursor = db.cursor(buffered=True)

        cursor.execute(
            "INSERT INTO moods (user_id, mood_value) VALUES (%s, %s)",
            (session["user_id"], mood_value)
        )

        db.commit()
        cursor.close()
        db.close()

        return redirect(url_for("dashboard"))

    return render_template("mood.html")


# ---------------- INSIGHTS ----------------
@app.route("/insights")
def insights():

    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Ranakadri123*",
        database="mindspace"
    )

    cursor = conn.cursor()

    # Get mood frequency
    cursor.execute("SELECT mood_value, COUNT(*) FROM moods WHERE user_id=%s GROUP BY mood_value",
        (session["user_id"],)
        )
    mood_data = cursor.fetchall()

    conn.close()

    mood_counts = {mood: count for mood, count in mood_data}

    message = ""
    avg_sentiment = "Neutral"

    if not mood_counts:
        message = "✨ Start tracking your moods to see insights."
        avg_sentiment = "No data yet"

    else:
        most_mood = max(mood_counts, key=mood_counts.get)

        if most_mood == "Angry":
            message = "😡 You seem to be feeling angry frequently. Try taking a pause or writing your thoughts in the journal."
            avg_sentiment = "Negative"

        elif most_mood == "Sad":
            message = "😢 You seem to be feeling sad lately. Reflecting through journaling might help you process your emotions."
            avg_sentiment = "Negative"

        elif most_mood == "Anxious":
            message = "😰 You seem to be feeling anxious often. A short breathing exercise might help calm your mind."
            avg_sentiment = "Neutral"

        elif most_mood == "Happy":
            message = "😊 Great! You seem to be feeling happy often. Keep doing things that bring you joy."
            avg_sentiment = "Positive"

        elif most_mood == "Calm":
            message = "😌 You seem calm and emotionally balanced. That's a wonderful state to maintain."
            avg_sentiment = "Positive"

        else:
            message = "✨ Your emotions seem balanced overall."
            avg_sentiment = "Neutral"

    return render_template(
        "insights.html",
        message=message,
        avg_sentiment=avg_sentiment,
        mood_data=mood_data
    )
# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))
@app.route("/chat", methods=["POST"])
def chat():

    user_message = request.json["message"]

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You are MindBot, a supportive mental wellness assistant."},
                {"role": "user", "content": user_message}
            ]
        )

        reply = response.choices[0].message.content

    except Exception as e:
        print("Groq error:", e)
        reply = "MindBot is having trouble responding right now."

    return jsonify({"reply": reply})


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)