# app.py
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from models import db, User, TBRBook
from flask_migrate import Migrate
import json
import random

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = "your_secret_key"

# Initialize DB & Migrate
db.init_app(app)
migrate = Migrate(app, db)

# ---------------- LOAD LOCAL BOOKS ----------------
try:
    with open("books.json", "r", encoding="utf-8") as f:
        LOCAL_BOOKS = json.load(f)
except:
    LOCAL_BOOKS = []

# ---------------- ROUTES ----------------
@app.route("/")
def home():
    return render_template("home.html")

@app.route("/mood/<mood_name>")
def mood_page(mood_name):
    mood_lower = mood_name.lower()
    mood_books = [book for book in LOCAL_BOOKS if mood_lower in [m.lower() for m in book.get("moods", [])]]
    random.shuffle(mood_books)
    recommended_books = mood_books[:5]
    return render_template("mood.html", mood=mood_name.capitalize(), books=recommended_books)

# Signup
@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        email = request.form['email']
        username = request.form['username']
        password = request.form['password']

        if User.query.filter((User.email==email)|(User.username==username)).first():
            flash("Email or username already exists!", "error")
            return redirect(url_for('signup'))

        new_user = User(email=email, username=username)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        session['user_id'] = new_user.id
        session['username'] = new_user.username
        flash("Signup successful!", "success")
        return redirect(url_for('home'))
    return render_template('signup.html')

# Login
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        # Safer way to get form data
        email_or_username = request.form.get('email_or_username')
        password = request.form.get('password')

        if not email_or_username or not password:
            flash("Please fill out all fields!", "error")
            return redirect(url_for('login'))

        # Check user in DB
        user = User.query.filter(
            (User.email==email_or_username) | (User.username==email_or_username)
        ).first()

        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash("Login successful!", "success")
            return redirect(url_for('home'))

        flash("Invalid credentials!", "error")
        return redirect(url_for('login'))

    return render_template('login.html')


# Logout
@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully!", "success")
    return redirect(url_for('home'))

# Add TBR
@app.route('/add_tbr', methods=['POST'])
def add_tbr():
    if 'user_id' not in session:
        return redirect('/login')

    # 🔒 safer way to get form data
    title = request.form.get('title', '').strip()
    author = request.form.get('author', '').strip()
    mood = request.form.get('mood', '').strip()

    # ❗ empty field check
    if not title or not author or not mood:
        flash("Please fill all fields ✨", "error")
        return redirect('/')

    # 🔍 CASE-INSENSITIVE check (better + faster)
    existing_book = TBRBook.query.filter(
        TBRBook.user_id == session['user_id'],
        db.func.lower(TBRBook.title) == title.lower(),
        db.func.lower(TBRBook.author) == author.lower()
    ).first()

    if existing_book:
        flash("Book already exists in your TBR 📚", "warning")
        return redirect('/my_tbr')

    # ✅ add only if not exists
    new_book = TBRBook(
        title=title,
        author=author,
        mood=mood,
        user_id=session['user_id']
    )

    db.session.add(new_book)
    db.session.commit()

    flash("Book added to your TBR 💖", "success")
    return redirect('/my_tbr')


# Pick random TBR
@app.route('/pick_tbr', methods=['POST'])
def pick_tbr():
    data = request.get_json()
    mood = data.get('mood', '').strip()

    if not mood:
        return jsonify({'status':'error','message':'Mood is required!'})

    # Case-insensitive filter using the correct model name
    books_for_mood = TBRBook.query.filter(TBRBook.mood.ilike(f"%{mood}%"),
                                          TBRBook.user_id==session.get('user_id')).all()

    if not books_for_mood:
        return jsonify({'status':'error', 'message': f'No books found for mood "{mood}"!'})

    book = random.choice(books_for_mood)
    return jsonify({'status':'success', 'book': {'title': book.title, 'author': book.author}})



# My TBR
@app.route('/my_tbr')
def my_tbr():
    if 'user_id' not in session:
        flash("Login required!")
        return redirect(url_for('login'))

    books = TBRBook.query.filter_by(user_id=session['user_id']).all()
    moods = {}
    for book in books:
        moods.setdefault(book.mood.capitalize(), []).append(book)
    return render_template('my_tbr.html', moods=moods)

# Delete TBR book
@app.route('/delete_tbr/<int:book_id>', methods=['DELETE'])
def delete_tbr(book_id):
    if 'user_id' not in session:
        return jsonify({'status':'error','message':'Login required!'})

    book = TBRBook.query.get_or_404(book_id)
    if book.user_id != session['user_id']:
        return jsonify({'status':'error','message':'Unauthorized!'})

    db.session.delete(book)
    db.session.commit()
    return jsonify({'status':'success'})

# ---------------- INIT DB ----------------
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True, port=8080)
