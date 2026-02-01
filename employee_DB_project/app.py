from flask import Flask, render_template, request, redirect, session
import sqlite3, os, json
import qrcode

app = Flask(__name__)
app.secret_key = "secret123"

DB_PATH = os.path.join("database", "employee.db")
last_deleted = {}

# --- DB Initialization ---
def init_db():
    os.makedirs("database", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employee (
            emp_name TEXT,
            gender TEXT,
            phone TEXT,
            email TEXT,
            designation TEXT,
            salary INTEGER,
            pf_amount INTEGER
        )
    """)
    conn.commit()
    conn.close()

init_db()

# --- Login ---
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form['username'] == 'admin' and request.form['password'] == 'admin':
            session['user'] = 'admin'
            return redirect('/index')
        return render_template('login.html', error="Invalid Login")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/')

@app.route('/index')
def index():
    if 'user' not in session:
        return redirect('/')
    return render_template('index.html')

@app.route('/add', methods=['POST'])
def add_employee():
    if 'user' not in session:
        return redirect('/')

    data = (
        request.form['emp_name'],
        request.form['gender'],
        request.form['phone'],
        request.form['email'],
        request.form['designation'],
        int(request.form['salary']),
        int(request.form['pf_amount'])
    )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO employee (emp_name, gender, phone, email, designation, salary, pf_amount)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, data)
    conn.commit()
    emp_id = cursor.lastrowid
    conn.close()

    generate_qr_file(emp_id)
    return render_template('success.html')

# --- Helper: Generate QR ---
def generate_qr_file(emp_id):
    os.makedirs("static/qr", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT rowid AS id, emp_name, gender, phone, email, designation, salary, pf_amount
        FROM employee WHERE rowid=?
    """, (emp_id,))
    emp = cursor.fetchone()
    conn.close()

    if emp:
        emp_data = {
            "id": emp[0],
            "emp_name": emp[1],
            "gender": emp[2],
            "phone": emp[3],
            "email": emp[4],
            "designation": emp[5],
            "salary": emp[6],
            "pf_amount": emp[7]
        }
        qr_string = json.dumps(emp_data)
        qr = qrcode.make(qr_string)
        qr_path = os.path.join("static", "qr", f"employee_{emp_id}.png")
        qr.save(qr_path)

@app.route('/generate_qr/<int:rowid>')
def generate_qr(rowid):
    if 'user' not in session:
        return redirect('/')
    generate_qr_file(rowid)
    return redirect('/view')

@app.route('/view', methods=['GET'])
def view():
    if 'user' not in session:
        return redirect('/')

    search_query = request.args.get("search", "").strip()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    if search_query:
        cursor.execute("""
            SELECT rowid AS id, emp_name, gender, phone, email, designation, salary, pf_amount
            FROM employee
            WHERE CAST(rowid AS TEXT) LIKE ? OR emp_name LIKE ?
        """, (f"%{search_query}%", f"%{search_query}%"))
    else:
        cursor.execute("""
            SELECT rowid AS id, emp_name, gender, phone, email, designation, salary, pf_amount
            FROM employee
        """)

    employees = cursor.fetchall()
    conn.close()

    undo = request.args.get("undo")
    return render_template('view.html', employees=employees, undo=undo, search_query=search_query)

@app.route('/delete/<int:rowid>')
def delete_employee(rowid):
    if 'user' not in session:
        return redirect('/')

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT emp_name, gender, phone, email, designation, salary, pf_amount FROM employee WHERE rowid=?", (rowid,))
    row = cursor.fetchone()

    if row:
        last_deleted['data'] = row
        cursor.execute("DELETE FROM employee WHERE rowid=?", (rowid,))
        conn.commit()

    conn.close()
    return redirect('/view?undo=true')

@app.route('/undo')
def undo():
    if 'user' not in session:
        return redirect('/')

    if 'data' in last_deleted:
        row = last_deleted['data']
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO employee (emp_name, gender, phone, email, designation, salary, pf_amount)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, row)
        conn.commit()
        conn.close()
        last_deleted.clear()

    return redirect('/view')

if __name__ == '__main__':
    app.run(debug=True)
