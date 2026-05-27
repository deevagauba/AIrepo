import os
import sqlite3
import requests
import hashlib
import secrets
from datetime import datetime
from functools import wraps
from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, session, flash)
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
GITHUB_TOKEN = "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"
DB_PATH = os.path.join(os.path.dirname(__file__), "database", "app.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db(); c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE, password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user', bio TEXT DEFAULT '',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        last_login TEXT, is_active INTEGER NOT NULL DEFAULT 1)""")
    c.execute("""CREATE TABLE IF NOT EXISTS search_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        query TEXT NOT NULL, repo_count INTEGER DEFAULT 0,
        searched_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""")
    c.execute("""CREATE TABLE IF NOT EXISTS saved_repos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        repo_name TEXT NOT NULL, repo_url TEXT NOT NULL,
        stars INTEGER DEFAULT 0, language TEXT DEFAULT '',
        description TEXT DEFAULT '',
        saved_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""")
    c.execute("""CREATE TABLE IF NOT EXISTS activity_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        action TEXT NOT NULL, detail TEXT DEFAULT '',
        ip_address TEXT DEFAULT '',
        logged_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)""")
    c.execute("""CREATE TABLE IF NOT EXISTS contact_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        email TEXT NOT NULL, subject TEXT NOT NULL, message TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'unread',
        sent_at TEXT NOT NULL DEFAULT (datetime('now')))""")
    admin_pw = hash_password("admin123")
    c.execute("INSERT OR IGNORE INTO users (name,email,password,role,bio) VALUES (?,?,?,?,?)",
              ("Admin","admin@repoai.com",admin_pw,"admin","Platform administrator."))
    conn.commit(); conn.close()

def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def log_activity(user_id, action, detail=""):
    try:
        conn = get_db()
        conn.execute("INSERT INTO activity_log (user_id,action,detail,ip_address) VALUES (?,?,?,?)",
                     (user_id, action, detail, request.remote_addr))
        conn.commit(); conn.close()
    except: pass

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated

# PUBLIC ROUTES
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/features")
def features():
    return render_template("features.html")

@app.route("/contact", methods=["GET","POST"])
def contact():
    success = False; error = None
    if request.method == "POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip()
        subject=request.form.get("subject","").strip(); message=request.form.get("message","").strip()
        if not all([name,email,subject,message]):
            error = "All fields are required."
        else:
            try:
                conn = get_db()
                conn.execute("INSERT INTO contact_messages (name,email,subject,message) VALUES (?,?,?,?)",
                             (name,email,subject,message))
                conn.commit(); conn.close(); success = True
            except: error = "Failed to send message."
    return render_template("contact.html", success=success, error=error)

# AUTH ROUTES
@app.route("/login", methods=["GET","POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=? AND is_active=1",(email,)).fetchone()
        conn.close()
        if user and user["password"] == hash_password(password):
            session["user_id"]=user["id"]; session["user_name"]=user["name"]; session["role"]=user["role"]
            conn=get_db(); conn.execute("UPDATE users SET last_login=datetime('now') WHERE id=?",(user["id"],))
            conn.commit(); conn.close()
            log_activity(user["id"],"LOGIN",f"From {request.remote_addr}")
            return redirect(url_for("dashboard"))
        else:
            error = "Invalid email or password."
    return render_template("login.html", error=error)

@app.route("/signup", methods=["GET","POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower()
        password=request.form.get("password",""); confirm=request.form.get("confirm","")
        if not name or not email or not password:
            error = "All fields are required."
        elif password != confirm:
            error = "Passwords do not match."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        else:
            try:
                conn=get_db()
                conn.execute("INSERT INTO users (name,email,password) VALUES (?,?,?)",
                             (name,email,hash_password(password)))
                conn.commit()
                user=conn.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
                conn.close(); log_activity(user["id"],"SIGNUP","New account")
                return redirect(url_for("login")+"?registered=1")
            except sqlite3.IntegrityError:
                error = "Email already registered."
    return render_template("signup.html", error=error)

@app.route("/logout")
@login_required
def logout():
    log_activity(session["user_id"],"LOGOUT")
    session.clear()
    return redirect(url_for("login"))

# APP ROUTES
@app.route("/dashboard")
@login_required
def dashboard():
    uid=session["user_id"]; conn=get_db()
    history=conn.execute("SELECT * FROM search_history WHERE user_id=? ORDER BY searched_at DESC LIMIT 10",(uid,)).fetchall()
    saved=conn.execute("SELECT * FROM saved_repos WHERE user_id=? ORDER BY saved_at DESC LIMIT 6",(uid,)).fetchall()
    ts=conn.execute("SELECT COUNT(*) FROM search_history WHERE user_id=?",(uid,)).fetchone()[0]
    sv=conn.execute("SELECT COUNT(*) FROM saved_repos WHERE user_id=?",(uid,)).fetchone()[0]
    conn.close()
    return render_template("dashboard.html",history=history,saved=saved,total_searches=ts,total_saved=sv)

@app.route("/analyze", methods=["POST"])
@login_required
def analyze():
    try:
        data=request.get_json(); query=data.get("query","").strip()
        if not query:
            return jsonify({"error":"Query cannot be empty."}),400
        headers={"Authorization":f"token {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}
        url=f"https://api.github.com/search/repositories?q={requests.utils.quote(query)}&sort=stars&order=desc&per_page=9"
        resp=requests.get(url,headers=headers,timeout=10)
        if resp.status_code==403:
            return jsonify({"error":"GitHub API rate limit reached. Add a token in .env to increase limits."}),429
        if resp.status_code!=200:
            return jsonify({"error":f"GitHub API error ({resp.status_code})."}),502
        repos=resp.json().get("items",[])
        conn=get_db()
        conn.execute("INSERT INTO search_history (user_id,query,repo_count) VALUES (?,?,?)",
                     (session["user_id"],query,len(repos)))
        conn.commit(); conn.close()
        log_activity(session["user_id"],"SEARCH",f"{query} -> {len(repos)} results")
        formatted=[]
        for r in repos:
            formatted.append({"id":r["id"],"name":r["full_name"],"url":r["html_url"],
                "description":r.get("description") or "No description provided.",
                "stars":r["stargazers_count"],"forks":r["forks_count"],
                "language":r.get("language") or "Unknown","updated":r["updated_at"][:10],
                "open_issues":r["open_issues_count"],"watchers":r.get("watchers_count",0),
                "topics":r.get("topics",[])[:4],
                "license":r.get("license",{}).get("spdx_id","") if r.get("license") else ""})
        best=max(formatted,key=lambda x:x["stars"]) if formatted else None
        insight=""
        if best:
            langs=list({r["language"] for r in formatted if r["language"]!="Unknown"})
            lang_str=", ".join(langs[:3]) if langs else "various languages"
            insight=(f"<strong>{len(formatted)}</strong> repos found for <em>'{query}'</em>. "
                     f"Top pick: <strong>{best['name']}</strong> — <strong>{best['stars']:,} ⭐</strong>. "
                     f"Technologies: {lang_str}. Last updated: {best['updated']}.")
        return jsonify({"repos":formatted,"insight":insight})
    except requests.exceptions.Timeout:
        return jsonify({"error":"GitHub API timed out."}),504
    except Exception as e:
        return jsonify({"error":str(e)}),500

@app.route("/save_repo", methods=["POST"])
@login_required
def save_repo():
    data=request.get_json()
    try:
        conn=get_db()
        ex=conn.execute("SELECT id FROM saved_repos WHERE user_id=? AND repo_url=?",(session["user_id"],data["url"])).fetchone()
        if ex: conn.close(); return jsonify({"status":"already_saved"})
        conn.execute("INSERT INTO saved_repos (user_id,repo_name,repo_url,stars,language,description) VALUES (?,?,?,?,?,?)",
                     (session["user_id"],data["name"],data["url"],data.get("stars",0),data.get("language",""),data.get("description","")))
        conn.commit(); conn.close()
        log_activity(session["user_id"],"SAVE_REPO",data["name"])
        return jsonify({"status":"saved"})
    except Exception as e:
        return jsonify({"status":"error","message":str(e)})

@app.route("/unsave_repo/<int:repo_id>", methods=["DELETE"])
@login_required
def unsave_repo(repo_id):
    conn=get_db()
    conn.execute("DELETE FROM saved_repos WHERE id=? AND user_id=?",(repo_id,session["user_id"]))
    conn.commit(); conn.close()
    return jsonify({"status":"removed"})

@app.route("/history")
@login_required
def history():
    conn=get_db()
    rows=conn.execute("SELECT * FROM search_history WHERE user_id=? ORDER BY searched_at DESC",(session["user_id"],)).fetchall()
    conn.close()
    return render_template("history.html",history=rows)

@app.route("/history/delete/<int:hid>", methods=["DELETE"])
@login_required
def delete_history(hid):
    conn=get_db()
    conn.execute("DELETE FROM search_history WHERE id=? AND user_id=?",(hid,session["user_id"]))
    conn.commit(); conn.close()
    return jsonify({"status":"deleted"})

@app.route("/saved")
@login_required
def saved():
    conn=get_db()
    rows=conn.execute("SELECT * FROM saved_repos WHERE user_id=? ORDER BY saved_at DESC",(session["user_id"],)).fetchall()
    conn.close()
    return render_template("saved.html",saved=rows)

@app.route("/profile", methods=["GET","POST"])
@login_required
def profile():
    conn=get_db()
    user=conn.execute("SELECT * FROM users WHERE id=?",(session["user_id"],)).fetchone()
    error=success=None
    if request.method=="POST":
        name=request.form.get("name","").strip(); bio=request.form.get("bio","").strip()
        old_pw=request.form.get("old_password",""); new_pw=request.form.get("new_password","")
        confirm_pw=request.form.get("confirm_password","")
        if name: conn.execute("UPDATE users SET name=? WHERE id=?",(name,session["user_id"])); session["user_name"]=name
        conn.execute("UPDATE users SET bio=? WHERE id=?",(bio,session["user_id"]))
        if old_pw:
            if user["password"]!=hash_password(old_pw): error="Current password incorrect."
            elif new_pw!=confirm_pw: error="New passwords do not match."
            elif len(new_pw)<6: error="Password must be 6+ characters."
            else: conn.execute("UPDATE users SET password=? WHERE id=?",(hash_password(new_pw),session["user_id"]))
        if not error: success="Profile updated successfully!"
        conn.commit()
        user=conn.execute("SELECT * FROM users WHERE id=?",(session["user_id"],)).fetchone()
    ts=conn.execute("SELECT COUNT(*) FROM search_history WHERE user_id=?",(session["user_id"],)).fetchone()[0]
    sv=conn.execute("SELECT COUNT(*) FROM saved_repos WHERE user_id=?",(session["user_id"],)).fetchone()[0]
    conn.close()
    return render_template("profile.html",user=user,error=error,success=success,total_searches=ts,total_saved=sv)

# ADMIN ROUTES
@app.route("/admin")
@login_required
@admin_required
def admin():
    conn=get_db()
    users=conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    logs=conn.execute("SELECT al.*,u.name,u.email FROM activity_log al JOIN users u ON al.user_id=u.id ORDER BY al.logged_at DESC LIMIT 100").fetchall()
    msgs=conn.execute("SELECT * FROM contact_messages ORDER BY sent_at DESC LIMIT 20").fetchall()
    stats={"total_users":conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
           "active_users":conn.execute("SELECT COUNT(*) FROM users WHERE is_active=1").fetchone()[0],
           "total_searches":conn.execute("SELECT COUNT(*) FROM search_history").fetchone()[0],
           "total_saved":conn.execute("SELECT COUNT(*) FROM saved_repos").fetchone()[0],
           "messages":conn.execute("SELECT COUNT(*) FROM contact_messages").fetchone()[0]}
    conn.close()
    return render_template("admin.html",users=users,logs=logs,stats=stats,messages=msgs)

@app.route("/admin/toggle_user/<int:uid>", methods=["POST"])
@login_required
@admin_required
def toggle_user(uid):
    conn=get_db(); user=conn.execute("SELECT is_active FROM users WHERE id=?",(uid,)).fetchone()
    if user:
        conn.execute("UPDATE users SET is_active=? WHERE id=?",(0 if user["is_active"] else 1,uid))
        conn.commit()
    conn.close(); return jsonify({"status":"ok"})

@app.route("/admin/delete_user/<int:uid>", methods=["DELETE"])
@login_required
@admin_required
def delete_user(uid):
    if uid==session["user_id"]: return jsonify({"error":"Cannot delete yourself"}),400
    conn=get_db(); conn.execute("DELETE FROM users WHERE id=?",(uid,)); conn.commit(); conn.close()
    return jsonify({"status":"deleted"})

@app.route("/api/db_status")
@login_required
@admin_required
def db_status():
    try:
        conn=get_db()
        tables=conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        result={t["name"]:conn.execute(f"SELECT COUNT(*) FROM {t['name']}").fetchone()[0] for t in tables}
        conn.close()
        return jsonify({"status":"ok","db_path":DB_PATH,"tables":result})
    except Exception as e:
        return jsonify({"status":"error","message":str(e)}),500

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
