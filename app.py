from flask import Flask, render_template, request, redirect, session, url_for,send_file
from reportlab.pdfgen import canvas
import io
import sqlite3
import os
import qrcode
import uuid

app = Flask(__name__)
app.secret_key = "schoolproject"

# Create QR folder
if not os.path.exists("static/qrcodes"):
    os.makedirs("static/qrcodes")

# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT,
                    password TEXT)''')

    c.execute('''CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    rollno TEXT,
    name TEXT,
    class TEXT,
    subject TEXT,
    examdate TEXT,
    qr TEXT
)''')

    conn.commit()
    conn.close()

init_db()

# ---------------- HOME ----------------
@app.route("/")
def home():
    return redirect("/login")

# ---------------- SIGNUP ----------------
@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("INSERT INTO users (username,password) VALUES (?,?)",
                  (username,password))
        conn.commit()
        conn.close()
        return redirect("/login")

    return render_template("signup.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        # -------- ADMIN LOGIN --------
        if username == "admin" and password == "admin123":
            session.clear()              # 🔥 IMPORTANT
            session["admin"] = True
            return redirect("/admin")

        # -------- USER LOGIN --------
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?",
                  (username,password))
        user = c.fetchone()
        conn.close()

        if user:
            session.clear()              # 🔥 IMPORTANT
            session["user"] = username
            return redirect("/dashboard")
        else:
            return "Invalid Login"

    return render_template("login.html")



# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("SELECT * FROM students WHERE username=?",
              (session["user"],))

    tickets = c.fetchall()
    conn.close()

    return render_template("dashboard.html", tickets=tickets)



# ---------------- GENERATE HALLTICKET ----------------
@app.route("/generate", methods=["GET","POST"])
def generate():
    if "user" not in session:
        return redirect("/login")

    if request.method == "POST":
        rollno = request.form["rollno"]
        name = request.form["name"]
        student_class = request.form["class"]
        subject = request.form["subject"]
        examdate = request.form["examdate"]

        # Create unique filename
        unique_id = str(uuid.uuid4())
        qr_filename = unique_id + ".png"
        qr_path = "static/qrcodes/" + qr_filename

        # QR data
        qr_data = f"""Roll No: {rollno}
Name: {name}
Class: {student_class}
Subject: {subject}
Exam Date: {examdate}"""

        # Generate QR
        qr = qrcode.make(qr_data)
        qr.save(qr_path)

        # Save to DB
        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("""
            INSERT INTO students
            (username, rollno, name, class, subject, examdate, qr)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user"],
            rollno,
            name,
            student_class,
            subject,
            examdate,
            qr_filename
        ))
        conn.commit()
        conn.close()

        return render_template("hallticket.html",
                               rollno=rollno,
                               name=name,
                               student_class=student_class,
                               subject=subject,
                               examdate=examdate,
                               qr=qr_filename)

    return render_template("generate.html")



@app.route("/admin")
def admin():
    if "admin" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # Total users
    c.execute("SELECT COUNT(*) FROM users")
    total_users = c.fetchone()[0]

    # Total tickets
    c.execute("SELECT COUNT(*) FROM students")
    total_tickets = c.fetchone()[0]

    # Search
    search = request.args.get("search")
    if search:
        c.execute("SELECT * FROM students WHERE rollno LIKE ? OR name LIKE ?",
                  ('%'+search+'%', '%'+search+'%'))
    else:
        c.execute("SELECT * FROM students")

    students = c.fetchall()
    conn.close()

    return render_template("admin.html",
                           students=students,
                           total_users=total_users,
                           total_tickets=total_tickets)
@app.route("/delete/<int:id>")
def delete(id):
    if "admin" not in session:
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("DELETE FROM students WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/admin")

@app.route("/download/<int:id>")
def download(id):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT * FROM students WHERE id=?", (id,))
    student = c.fetchone()
    conn.close()

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer)

    p.drawString(100, 800, "Hall Ticket")
    p.drawString(100, 780, f"Roll No: {student[2]}")
    p.drawString(100, 760, f"Name: {student[3]}")
    p.drawString(100, 740, f"Class: {student[4]}")
    p.drawString(100, 720, f"Subject: {student[5]}")
    p.drawString(100, 700, f"Exam Date: {student[6]}")


    qr_file = "static/qrcodes/" + student[7]
    p.drawImage(qr_file, 100, 550, width=150, height=150)


    p.save()
    buffer.seek(0)

    return send_file(buffer,
                     as_attachment=True,
                     download_name="HallTicket.pdf",
                     mimetype='application/pdf')


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    app.run(debug=True)
