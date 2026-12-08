import os
from datetime import datetime, timezone

import requests
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-only-change-this-before-deploy")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///jarvis.db").replace(
    "postgres://", "postgresql://", 1
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "false").lower() == "true"
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024

db = SQLAlchemy(app)
csrf = CSRFProtect(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class Conversation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False, default="New conversation")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    messages = db.relationship("Message", backref="conversation", cascade="all, delete-orphan",
                               order_by="Message.created_at")


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("conversation.id"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session or current_user() is None:
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please log in again."}), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user():
    return db.session.get(User, session.get("user_id"))


def call_gemini(history, prompt):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("JARVIS AI is not configured yet. Add GEMINI_API_KEY in the hosting environment.")

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    contents = []
    for message in history[-12:]:
        if message.role not in ("user", "assistant"):
            continue
        contents.append({
            "role": "user" if message.role == "user" else "model",
            "parts": [{"text": message.content}]
        })
    contents.append({"role": "user", "parts": [{"text": prompt}]})

    payload = {
        "system_instruction": {
            "parts": [{"text": "You are JARVIS, a helpful, clear, respectful personal AI assistant. "
                               "Answer accurately. If unsure, say so. Use concise explanations and "
                               "format code in Markdown code fences when useful."}]
        },
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1200}
    }
    response = requests.post(url, params={"key": api_key}, json=payload, timeout=45)
    if response.status_code >= 400:
        raise RuntimeError(f"AI provider returned an error (HTTP {response.status_code}). Please try again later.")
    data = response.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("JARVIS could not read the AI response. Please try again.")


@app.context_processor
def inject_csrf_token():
    from flask_wtf.csrf import generate_csrf
    return {"csrf_token_value": generate_csrf()}


@app.route("/")
def index():
    return redirect(url_for("chat") if "user_id" in session else url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or len(name) > 80 or not email or len(email) > 160 or len(password) < 8:
            flash("Enter a valid name, email and password (at least 8 characters).", "error")
            return render_template("register.html")
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
            return render_template("register.html")
        user = User(name=name, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        session["user_id"] = user.id
        return redirect(url_for("chat"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not check_password_hash(user.password_hash, password):
            flash("Incorrect email or password.", "error")
            return render_template("login.html")
        session.clear()
        session["user_id"] = user.id
        return redirect(url_for("chat"))
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/chat")
@login_required
def chat():
    conversations = Conversation.query.filter_by(user_id=session["user_id"]).order_by(
        Conversation.updated_at.desc()
    ).all()
    return render_template("chat.html", user=current_user(), conversations=conversations)


@app.route("/api/conversations", methods=["POST"])
@login_required
def create_conversation():
    conversation = Conversation(user_id=session["user_id"], title="New conversation")
    db.session.add(conversation)
    db.session.commit()
    return jsonify({"id": conversation.id, "title": conversation.title})


@app.route("/api/conversations/<int:conversation_id>", methods=["GET", "DELETE"])
@login_required
def conversation_detail(conversation_id):
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=session["user_id"]).first_or_404()
    if request.method == "DELETE":
        db.session.delete(conversation)
        db.session.commit()
        return jsonify({"ok": True})
    return jsonify({
        "id": conversation.id,
        "title": conversation.title,
        "messages": [{"role": m.role, "content": m.content} for m in conversation.messages]
    })


@app.route("/api/conversations/<int:conversation_id>/messages", methods=["POST"])
@login_required
def send_message(conversation_id):
    conversation = Conversation.query.filter_by(id=conversation_id, user_id=session["user_id"]).first_or_404()
    body = request.get_json(silent=True) or {}
    prompt = str(body.get("message", "")).strip()
    if not prompt:
        return jsonify({"error": "Please type a message."}), 400
    if len(prompt) > 4000:
        return jsonify({"error": "Message is too long. Please keep it under 4,000 characters."}), 400

    history = list(conversation.messages)
    user_message = Message(conversation_id=conversation.id, role="user", content=prompt)
    db.session.add(user_message)
    if conversation.title == "New conversation":
        conversation.title = prompt[:48] + ("…" if len(prompt) > 48 else "")
    conversation.updated_at = datetime.now(timezone.utc)
    db.session.commit()

    try:
        answer = call_gemini(history, prompt)
    except requests.Timeout:
        db.session.delete(user_message)
        db.session.commit()
        return jsonify({"error": "JARVIS timed out. Please try again."}), 504
    except requests.RequestException:
        db.session.delete(user_message)
        db.session.commit()
        return jsonify({"error": "Could not connect to the AI service. Check your connection and try again."}), 502
    except RuntimeError as exc:
        db.session.delete(user_message)
        db.session.commit()
        return jsonify({"error": str(exc)}), 503

    db.session.add(Message(conversation_id=conversation.id, role="assistant", content=answer))
    conversation.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"reply": answer, "title": conversation.title})


@app.route("/api/stats")
@login_required
def stats():
    user_id = session["user_id"]
    conversations = Conversation.query.filter_by(user_id=user_id).count()
    messages = db.session.query(Message).join(Conversation).filter(Conversation.user_id == user_id).count()
    return jsonify({"conversations": conversations, "messages": messages})


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
