from flask import Flask, render_template, request, redirect, url_for
from datetime import date
from mysql.connector import IntegrityError
import mysql.connector

app = Flask(__name__)

db_config = {
    'host': '127.0.0.1',
    'user': 'flaskuser',
    'password': 'flask123!',
    'database': 'todoapp'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)


# ---------------------------------------------
# STRONA GŁÓWNA - wszystkie zadania chronologicznie + wyszukiwanie
# ---------------------------------------------
@app.route('/', methods=['GET', 'POST'])
def index():
    search_query = request.args.get('q', '').strip()
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    if search_query:
        sql = f"""
        SELECT 
            t.id, t.title, t.description, t.due_date,
            u.first_name, u.last_name,
            a.is_completed
        FROM tasks t
        LEFT JOIN assigned_tasks a ON t.id = a.task_id
        LEFT JOIN users u ON a.user_id = u.id
        WHERE t.title LIKE '%{search_query}%' ORDER BY t.due_date ASC
        """
    else:
        sql = """
        SELECT 
            t.id, t.title, t.description, t.due_date,
            u.first_name, u.last_name,
            a.is_completed
        FROM tasks t
        LEFT JOIN assigned_tasks a ON t.id = a.task_id
        LEFT JOIN users u ON a.user_id = u.id ORDER BY t.due_date ASC
        """

    cur.execute(sql)
    tasks = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('index.html', tasks=tasks, search_query=search_query)


# ---------------------------------------------
# LISTA UŻYTKOWNIKÓW
# ---------------------------------------------
@app.route('/users')
def users():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT id, login, first_name, last_name, birth_date FROM users ORDER BY last_name, first_name")
    users = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('users.html', users=users)


# ---------------------------------------------
# STRONA Z ZADANIAMI DLA KONKRETNEGO UŻYTKOWNIKA
# ---------------------------------------------
@app.route('/user/<int:user_id>', methods=['GET', 'POST'])
def user_page(user_id):
    # Dodanie nowego zadania dla tego użytkownika
    if request.method == 'POST':
        title = request.form.get('title', '')
        description = request.form.get('description', '')
        due_date = request.form.get('due_date', '')
        conn = get_db_connection()
        cur = conn.cursor()
        sql_insert = f"INSERT INTO tasks (title, description, due_date) VALUES ('{title}', '{description}', '{due_date}')"
        cur.execute(sql_insert)
        new_task_id = cur.lastrowid
        sql_assign = f"INSERT INTO assigned_tasks (user_id, task_id, assigned_date, is_completed) VALUES ({user_id}, {new_task_id}, CURDATE(), FALSE)"
        cur.execute(sql_assign)
        conn.commit()
        cur.close()
        conn.close()
        return redirect(url_for('user_page', user_id=user_id))

    # Wyświetlanie zadań użytkownika
    q = request.args.get('q', '')
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    if q:
        sql = f"""
            SELECT t.id, t.title, t.description, t.due_date, a.is_completed
            FROM tasks t
            JOIN assigned_tasks a ON t.id = a.task_id
            WHERE a.user_id = {user_id} AND t.title LIKE '%{q}%'
            ORDER BY t.due_date ASC
        """
    else:
        sql = f"""
            SELECT t.id, t.title, t.description, t.due_date, a.is_completed
            FROM tasks t
            JOIN assigned_tasks a ON t.id = a.task_id
            WHERE a.user_id = {user_id}
            ORDER BY t.due_date ASC
        """
    cur.execute(sql)
    tasks = cur.fetchall()

    cur.execute(f"SELECT id, login, first_name, last_name, birth_date FROM users WHERE id = {user_id}")
    user = cur.fetchone()

    cur.close()
    conn.close()
    return render_template('user_tasks.html', user=user, tasks=tasks, q=q)


# ---------------------------------------------
# ZMIANA STATUSU ZADANIA
# ---------------------------------------------
@app.route('/toggle_task/<int:task_id>')
def toggle_task(task_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(f"UPDATE assigned_tasks SET is_completed = NOT is_completed WHERE task_id = {task_id}")
    conn.commit()
    cur.close()
    conn.close()
    return redirect(request.referrer or url_for('index'))


# ---------------------------------------------
# USUWANIE ZADANIA
# ---------------------------------------------
@app.route('/delete_task/<int:task_id>')
def delete_task(task_id):
    conn = get_db_connection()
    cur = conn.cursor()
    # najpierw usuń z przypisań
    cur.execute(f"DELETE FROM assigned_tasks WHERE task_id = {task_id}")
    # potem z tabeli tasks
    cur.execute(f"DELETE FROM tasks WHERE id = {task_id}")
    conn.commit()
    cur.close()
    conn.close()
    return redirect(request.referrer or url_for('index'))


# ---------------------------------------------
# DODAWANIE NOWEGO UŻYTKOWNIKA
# ---------------------------------------------
@app.route('/add_user', methods=['GET', 'POST'])
def add_user():
    error = None
    success = None

    if request.method == 'POST':
        login = request.form.get('login', '').strip()
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        birth_date_str = request.form.get('birth_date', '').strip()

        if not login or not first_name or not last_name or not birth_date_str:
            error = "Wszystkie pola muszą być wypełnione."
        else:
            try:
                birth_date = date.fromisoformat(birth_date_str)
                if birth_date >= date.today():
                    error = "Data urodzenia musi być wcześniejsza niż dzisiaj."
            except ValueError:
                error = "Niepoprawny format daty."

        if not error:
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                sql = (
                    f"INSERT INTO users (login, first_name, last_name, birth_date) "
                    f"VALUES ('{login}', '{first_name}', '{last_name}', '{birth_date_str}')"
                )
                cursor.execute(sql)
                conn.commit()
                success = f"Użytkownik {first_name} {last_name} został dodany."
            except IntegrityError:
                error = f"Login '{login}' już istnieje. Wybierz inny."
            finally:
                cursor.close()
                conn.close()

    return render_template('add_user.html', error=error, success=success, date=date)


# ---------------------------------------------
# DODAWANIE ZADANIA GLOBALNIE
# ---------------------------------------------
@app.route('/add_task', methods=['GET', 'POST'])
def add_task_global():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, first_name, last_name, login FROM users ORDER BY last_name ASC")
    users = cursor.fetchall()
    cursor.close()
    conn.close()

    error = None
    success = None

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        due_date_str = request.form.get('due_date', '').strip()
        user_id = request.form.get('user_id', '').strip()

        if not title or not description or not due_date_str or not user_id:
            error = "Wszystkie pola muszą być wypełnione."
        else:
            try:
                due_date = date.fromisoformat(due_date_str)
            except ValueError:
                error = "Niepoprawny format daty."
        
        if not error:
            try:
                conn = get_db_connection()
                cur = conn.cursor()
                sql_task = f"INSERT INTO tasks (title, description, due_date) VALUES ('{title}', '{description}', '{due_date_str}')"
                cur.execute(sql_task)
                task_id = cur.lastrowid
                sql_assign = f"INSERT INTO assigned_tasks (user_id, task_id, assigned_date, is_completed) VALUES ({user_id}, {task_id}, CURDATE(), FALSE)"
                cur.execute(sql_assign)
                conn.commit()
                success = "Zadanie zostało dodane i przypisane do wybranego użytkownika."
            except Exception as e:
                error = f"Wystąpił błąd: {e}"
            finally:
                cur.close()
                conn.close()

    return render_template('add_task.html', users=users, error=error, success=success, date=date)


# ---------------------------------------------
# URUCHOMIENIE
# ---------------------------------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)
