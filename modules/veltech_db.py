import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance", "veltech.db")

SEED_STUDENT = {
    "reg_no": "22UECS0770",
    "student_name": "Z SUNGJEMMENLA AIER",
    "serial_no": "C250769",
    "programme": "Computer Science & Engineering",
    "semester": "1",
    "month_year": "Nov.2022",
    "sgpa": 8.5,
    "cgpa": 8.5,
    "credits_earned": 24,
}

SEED_COURSES = [
    ("10210BM101", "Biology for Engineers", 2, "A", 9),
    ("10210CS102", "Computational Thinking for Problem Solving", 3, "A", 9),
    ("10210CS302", "Computational Thinking Laboratory", 1, "A", 9),
    ("10210EE201", "Basic Electrical, Electronics & Measurement Engineering", 3, "B", 8),
    ("10210EE204", "Introduction to Engineering", 3, "S", 10),
    ("10210EN201", "Professional Communication - I", 2, "A", 9),
    ("10210MA101", "Linear Algebra for Computing", 4, "D", 6),
    ("10210PH101", "Semiconductor Physics", 3, "B", 8),
    ("10210PH301", "Modern Physics Laboratory", 1, "S", 10),
    ("10213NC107", "National Cadet Corps Army Theory - I", 1, "S", 10),
    ("10213NC307", "National Cadet Corps Army Practical - I", 1, "S", 10),
    ("10217GE901", "Engineers and Society", 1, "S", 10),
]


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            reg_no TEXT PRIMARY KEY,
            student_name TEXT NOT NULL,
            serial_no TEXT NOT NULL,
            programme TEXT,
            semester TEXT,
            month_year TEXT,
            sgpa REAL,
            cgpa REAL,
            credits_earned INTEGER
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reg_no TEXT NOT NULL,
            course_code TEXT NOT NULL,
            course_title TEXT NOT NULL,
            credits INTEGER,
            grade TEXT NOT NULL,
            grade_point INTEGER,
            FOREIGN KEY (reg_no) REFERENCES students(reg_no)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS verification_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            reg_no TEXT,
            student_name TEXT,
            verdict TEXT NOT NULL,
            trust_score REAL NOT NULL,
            summary TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Refresh seed record cleanly so courses and metadata always match the official marksheet
    cur.execute("DELETE FROM courses WHERE reg_no = ?", (SEED_STUDENT["reg_no"],))
    cur.execute("DELETE FROM students WHERE reg_no = ?", (SEED_STUDENT["reg_no"],))

    cur.execute("""
        INSERT INTO students (reg_no, student_name, serial_no, programme, semester, month_year, sgpa, cgpa, credits_earned)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        SEED_STUDENT["reg_no"],
        SEED_STUDENT["student_name"],
        SEED_STUDENT["serial_no"],
        SEED_STUDENT["programme"],
        SEED_STUDENT["semester"],
        SEED_STUDENT["month_year"],
        SEED_STUDENT["sgpa"],
        SEED_STUDENT["cgpa"],
        SEED_STUDENT["credits_earned"],
    ))
    for code, title, credits, grade, gp in SEED_COURSES:
        cur.execute("""
            INSERT INTO courses (reg_no, course_code, course_title, credits, grade, grade_point)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (SEED_STUDENT["reg_no"], code, title, credits, grade, gp))

    conn.commit()
    conn.close()


def lookup_student(reg_no: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM students WHERE UPPER(reg_no) = UPPER(?)", (reg_no.strip(),))
    student = cur.fetchone()
    if not student:
        conn.close()
        return None
    cur.execute("SELECT * FROM courses WHERE UPPER(reg_no) = UPPER(?) ORDER BY id ASC", (reg_no.strip(),))
    courses = [dict(r) for r in cur.fetchall()]
    conn.close()
    data = dict(student)
    data["courses"] = courses
    return data


def log_verification(filename, reg_no, student_name, verdict, trust_score, summary):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO verification_logs (filename, reg_no, student_name, verdict, trust_score, summary)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (filename, reg_no, student_name, verdict, trust_score, summary))
    conn.commit()
    conn.close()


def get_recent_logs(limit=15):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM verification_logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows
