# -*- coding: utf-8 -*-
"""
Student Performance Analyzer (SPA)
Python + MySQL Mini Project
II Year CSE & CST (2024-2028)
"""

import pymysql as mysql_connector
import pymysql.cursors
import csv
import hashlib
import datetime
import os
import getpass

# ============================
#  DATABASE CONFIGURATION
# ============================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Akankasha@11",
    "database": "spa_db"
}

# ============================
#  GLOBAL SESSION
# ============================

current_user = {
    "id": None,
    "username": None,
    "role": None,
    "student_id": None
}

# ============================
#  SECURITY QUESTIONS (single source of truth)
# ============================

QUESTIONS = {
    "1": "What is the name of your first school?",
    "2": "What was the nickname your friends gave you?",
    "3": "What was the first thing you bought with your own saved money?",
    "4": "What the name of a teacher who inspired you?",
    "5": "What city were you born in?"
}

# ============================
#  UTILITY HELPERS
# ============================

def get_connection():
    return mysql_connector.connect(**DB_CONFIG)


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def print_table(headers, rows):
    if not rows:
        print("  (no records found)")
        return
    col_widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val)))
    sep = "+-" + "-+-".join("-" * w for w in col_widths) + "-+"
    fmt = "| " + " | ".join("{:<" + str(w) + "}" for w in col_widths) + " |"
    print(sep)
    print(fmt.format(*[str(h) for h in headers]))
    print(sep)
    for row in rows:
        print(fmt.format(*[str(v) for v in row]))
    print(sep)


def confirm(prompt="Are you sure? (yes/no): "):
    return input(prompt).strip().lower() == "yes"


# ============================
#  AUDIT LOG
# ============================

def log_audit(action, details=""):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO audit_log (user_id, action, details, timestamp) VALUES (%s, %s, %s, %s)",
            (current_user["id"], action, details, datetime.datetime.now())
        )
        conn.commit()
    except Exception as e:
        print("  [audit warning]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


# ============================
#  LOGIN SYSTEM
# ============================

def get_security_question(user_id):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT security_question FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
        return row[0] if row and row[0] else None
    except:
        return None
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def set_security_question(user_id):
    print("\n  [!] No security question set for your account.")
    print("  Please set one now for password recovery.\n")
    for key, q in QUESTIONS.items():
        print("  [" + key + "] " + q)
    while True:
        choice = input("\n  Choose (1-5): ").strip()
        if choice in QUESTIONS:
            break
        print("  [!] Invalid choice. Please enter 1-5.")
    answer = input("  Answer: ").strip().lower()
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "UPDATE users SET security_question = %s, security_answer_hash = %s WHERE id = %s",
            (QUESTIONS[choice], hash_password(answer), user_id)
        )
        conn.commit()
        print("  Security question set successfully!")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def forgot_password():
    print("\n-- Forgot Password --")
    username = input("  Enter your username: ").strip()
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, security_question, security_answer_hash FROM users WHERE LOWER(username) = LOWER(%s)",
            (username,)
        )
        row = cur.fetchone()
    except Exception as e:
        print("  [error] Database error:", e)
        return
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass

    if not row:
        print("  [!] Username not found.")
        return

    user_id, question, answer_hash = row

    if not question or not answer_hash:
        set_security_question(user_id)
        print("\n  Now let's reset your password.")
        new_pass = getpass.getpass("  New Password: ")
        confirm_pass = getpass.getpass("  Confirm New Password: ")
        if new_pass != confirm_pass:
            print("  [!] Passwords do not match.")
            return
        if len(new_pass) < 6:
            print("  [!] Password must be at least 6 characters.")
            return
        try:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (hash_password(new_pass), user_id)
            )
            conn.commit()
            log_audit("FORGOT_PASSWORD_RESET", "username=" + username)
            print("  Password reset successfully! Please log in.")
        except Exception as e:
            print("  [error]", e)
        finally:
            try:
                cur.close()
                conn.close()
            except:
                pass
        return

    print("")
    print("  Security Question: " + question)
    print("  (Tip: After answering, you can keep, change, or update your security question)")
    print("")

    # Verify answer BEFORE showing options
    while True:
        answer = input("  Your Answer: ").strip().lower()
        if hash_password(answer) == answer_hash:
            break
        print("  [!] Incorrect answer. Please enter the correct answer you set earlier.")
        print("")

    print("")
    print("  [1] Continue with the same security question")
    print("  [2] Change to a different security question")
    print("  [3] Keep the same question but update the answer")
    print("")
    while True:
        sq_choice = input("  Choice: ").strip()
        if sq_choice in ("1", "2", "3"):
            break
        print("  [!] Please enter 1, 2, or 3.")

    if sq_choice == "2":
        print("\n  Choose a new security question:")
        for key, q in QUESTIONS.items():
            print("  [" + key + "] " + q)
        while True:
            q_pick = input("  Choose (1-5): ").strip()
            if q_pick in QUESTIONS:
                break
            print("  [!] Invalid choice.")
        new_sq_question = QUESTIONS[q_pick]
        while True:
            new_sq_answer = input("  New Answer: ").strip().lower()
            if new_sq_answer:
                break
            print("  [!] Please enter an answer. Answer cannot be empty.")
        try:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET security_question = %s, security_answer_hash = %s WHERE id = %s",
                (new_sq_question, hash_password(new_sq_answer), user_id)
            )
            conn.commit()
            print("  Security question updated successfully.")
        except Exception as e:
            print("  [error]", e)
        finally:
            try:
                cur.close()
                conn.close()
            except:
                pass

    elif sq_choice == "3":
        while True:
            new_sq_answer = input("\n  Enter your new answer for the same question: ").strip().lower()
            if new_sq_answer:
                break
            print("  [!] Please enter an answer. Answer cannot be empty.")
        try:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET security_answer_hash = %s WHERE id = %s",
                (hash_password(new_sq_answer), user_id)
            )
            conn.commit()
            print("  Security answer updated successfully.")
        except Exception as e:
            print("  [error]", e)
        finally:
            try:
                cur.close()
                conn.close()
            except:
                pass
    # sq_choice == "1" → keep everything as-is, do nothing

    print("\n  Now reset your password.")
    while True:
            new_pass = getpass.getpass("  New Password: ")
            if len(new_pass) < 6:
                print("  [!] Password must be at least 6 characters. Try again.")
                continue
            confirm_pass = getpass.getpass("  Confirm New Password: ")
            if new_pass != confirm_pass:
                print("  [!] Passwords do not match. Try again.")
                continue
            break

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (hash_password(new_pass), user_id)
        )
        conn.commit()
        log_audit("FORGOT_PASSWORD_RESET", "username=" + username)
        print("  Password reset successfully! Please log in with your new password.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def login():
    attempts = 0
    while True:
        print("\n" + "=" * 50)
        print("   STUDENT PERFORMANCE ANALYZER - LOGIN")
        print("=" * 50)

        username = input("  Username: ").strip()
        password = getpass.getpass("  Password: ")
        pwd_hash = hash_password(password)

        try:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute(
                "SELECT id, username, role, is_active FROM users WHERE LOWER(username) = LOWER(%s) AND password_hash = %s",
                (username, pwd_hash)
            )
            row = cur.fetchone()
        except Exception as e:
            print("  [error] Database error:", e)
            continue
        finally:
            try:
                cur.close()
                conn.close()
            except:
                pass

        if not row:
            log_audit("LOGIN_FAIL", "username=" + username)
            attempts += 1
            print("  [!] Invalid username or password. Please try again.")
            if attempts >= 1:
                print("\n  Attempt Failed.")
                print("  [1] Try again")
                print("  [2] Forgot Password?")
                print("  [0] Exit")
                opt = input("  Choice: ").strip()
                if opt == "2":
                    forgot_password()
                    attempts = 0
                    continue
                elif opt == "0":
                    return False
                else:
                    attempts = 0
                    continue
            continue

        user_id, db_username, role, is_active = row

        if not is_active:
            print("  [!] This account has been disabled. Contact admin.")
            continue

        current_user["id"] = user_id
        current_user["username"] = db_username
        current_user["role"] = role

        if role == "student":
            try:
                conn = get_connection()
                cur = conn.cursor()
                cur.execute("SELECT id FROM students WHERE user_id = %s", (user_id,))
                sr = cur.fetchone()
                current_user["student_id"] = sr[0] if sr else None
            except:
                pass
            finally:
                try:
                    cur.close()
                    conn.close()
                except:
                    pass

        log_audit("LOGIN_SUCCESS", "role=" + role)
        print("\n  Welcome, " + db_username + "!  (role: " + role + ")")

        # Check if security question is set, if not prompt to set it
        if not get_security_question(user_id):
            set_security_question(user_id)

        return True


def logout():
    log_audit("LOGOUT", "username=" + str(current_user["username"]))
    for k in current_user:
        current_user[k] = None
    print("\n  Logged out. Goodbye!")


# ============================
#  CHANGE PASSWORD
# ============================

def get_current_hash():
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT password_hash FROM users WHERE id = %s", (current_user["id"],))
        row = cur.fetchone()
        return row[0] if row else ""
    except:
        return ""
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def change_password():
    print("\n-- Change Password --")
    old_pass = getpass.getpass("  Current Password: ")
    if hash_password(old_pass) != get_current_hash():
        print("  [!] Current password is incorrect.")
        return
    new_pass = getpass.getpass("  New Password: ")
    confirm_pass = getpass.getpass("  Confirm New Password: ")
    if new_pass != confirm_pass:
        print("  [!] Passwords do not match.")
        return
    if len(new_pass) < 6:
        print("  [!] Password must be at least 6 characters.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (hash_password(new_pass), current_user["id"])
        )
        conn.commit()
        log_audit("CHANGE_PASSWORD", "user=" + str(current_user["username"]))
        print("  Password changed successfully!")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


# ============================
#  STUDENT CRUD
# ============================

def add_student():
    print("\n-- Add Student --")

    while True:
        name = input("  Name       : ").strip()
        if not name:
            print("  [!] Name cannot be empty.")
        elif any(char.isdigit() for char in name):
            print("  [!] Name cannot contain numbers.")
        elif len(name) < 2:
            print("  [!] Name too short.")
        else:
            break

    while True:
        dept = input("  Department : ").strip()
        if not dept:
            print("  [!] Department cannot be empty.")
        elif any(char.isdigit() for char in dept):
            print("  [!] Department name cannot contain numbers.")
        else:
            break

    while True:
        try:
            marks = float(input("  Marks (0-100): ").strip())
            if 0 <= marks <= 100:
                break
            print("  [!] Marks must be between 0 and 100.")
        except ValueError:
            print("  [!] Please enter a numeric value.")

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO students (name, department, marks, enrolled_at) VALUES (%s, %s, %s, %s)",
            (name, dept, marks, datetime.datetime.now())
        )
        conn.commit()
        sid = cur.lastrowid
        log_audit("ADD_STUDENT", "id=" + str(sid) + " name=" + name)
        print("  Student '" + name + "' added with ID " + str(sid) + ".")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def view_students():
    print("\n-- All Students --")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, name, department, marks, enrolled_at FROM students ORDER BY id")
        rows = cur.fetchall()
        print_table(["ID", "Name", "Department", "Marks", "Enrolled At"], rows)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def search_by_dept():
    print("\n-- Search by Department --")
    dept = input("  Department: ").strip()
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, department, marks FROM students WHERE LOWER(department) = LOWER(%s) ORDER BY marks DESC",
            (dept,)
        )
        rows = cur.fetchall()
        # S.No is generated fresh per result set: 1, 2, 3...
        numbered = [(i + 1, row[0], row[1], row[2], row[3]) for i, row in enumerate(rows)]
        print_table(["S.No", "ID", "Name", "Department", "Marks"], numbered)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def search_by_id():
    print("\n-- Search by ID --")
    try:
        sid = int(input("  Student ID: ").strip())
    except ValueError:
        print("  [!] Invalid ID. Please enter a number.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, department, marks, enrolled_at FROM students WHERE id = %s",
            (sid,)
        )
        rows = cur.fetchall()
        if not rows:
            print("  [!] No student found with ID " + str(sid) + ".")
        else:
            # S.No = 1 for a single record lookup
            numbered = [(i + 1, row[0], row[1], row[2], row[3], row[4]) for i, row in enumerate(rows)]
            print_table(["S.No", "ID", "Name", "Department", "Marks", "Enrolled At"], numbered)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def search_by_marks():
    print("\n-- Search by Marks --")
    print("  [1] Exact marks")
    print("  [2] Marks range  (e.g. 75 to 90)")
    print("  [3] Above a value")
    print("  [4] Below a value")
    choice = input("  Choice: ").strip()
    try:
        conn = get_connection()
        cur = conn.cursor()

        if choice == "1":
            try:
                val = float(input("  Marks: ").strip())
            except ValueError:
                print("  [!] Invalid number.")
                return
            cur.execute(
                "SELECT id, name, department, marks FROM students WHERE marks = %s ORDER BY id",
                (val,)
            )

        elif choice == "2":
            try:
                low  = float(input("  From (min marks): ").strip())
                high = float(input("  To   (max marks): ").strip())
            except ValueError:
                print("  [!] Invalid number.")
                return
            if low > high:
                print("  [!] Min marks cannot be greater than max marks.")
                return
            cur.execute(
                "SELECT id, name, department, marks FROM students WHERE marks BETWEEN %s AND %s ORDER BY marks DESC",
                (low, high)
            )

        elif choice == "3":
            try:
                val = float(input("  Above: ").strip())
            except ValueError:
                print("  [!] Invalid number.")
                return
            cur.execute(
                "SELECT id, name, department, marks FROM students WHERE marks > %s ORDER BY marks DESC",
                (val,)
            )

        elif choice == "4":
            try:
                val = float(input("  Below: ").strip())
            except ValueError:
                print("  [!] Invalid number.")
                return
            cur.execute(
                "SELECT id, name, department, marks FROM students WHERE marks < %s ORDER BY marks ASC",
                (val,)
            )

        else:
            print("  [!] Invalid choice.")
            return

        rows = cur.fetchall()
        # S.No always starts from 1 for each search result
        numbered = [(i + 1, row[0], row[1], row[2], row[3]) for i, row in enumerate(rows)]
        print_table(["S.No", "ID", "Name", "Department", "Marks"], numbered)

    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def update_student():
    print("\n-- Update Student --")
    try:
        sid = int(input("  Student ID: ").strip())
    except ValueError:
        print("  Invalid ID.")
        return
    print("  What to update?  1) Marks   2) Department")
    choice = input("  Choice: ").strip()
    try:
        conn = get_connection()
        cur = conn.cursor()
        if choice == "1":
            while True:
                try:
                    new_marks = float(input("  New marks (0-100): ").strip())
                    if 0 <= new_marks <= 100:
                        break
                    print("  [!] Marks must be between 0 and 100.")
                except ValueError:
                    print("  [!] Please enter a numeric value.")
            cur.execute("UPDATE students SET marks = %s WHERE id = %s", (new_marks, sid))
            log_audit("UPDATE_STUDENT", "id=" + str(sid) + " marks=" + str(new_marks))
        elif choice == "2":
            while True:
                new_dept = input("  New department: ").strip()
                if not new_dept:
                    print("  [!] Department cannot be empty.")
                elif any(char.isdigit() for char in new_dept):
                    print("  [!] Department name cannot contain numbers.")
                else:
                    break
            cur.execute("UPDATE students SET department = %s WHERE id = %s", (new_dept, sid))
            log_audit("UPDATE_STUDENT", "id=" + str(sid) + " dept=" + new_dept)
        else:
            print("  Invalid choice.")
            return
        if cur.rowcount == 0:
            print("  No student found with that ID.")
        else:
            conn.commit()
            print("  Record updated successfully.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def delete_student():
    print("\n-- Delete Student --")
    try:
        sid = int(input("  Student ID to delete: ").strip())
    except ValueError:
        print("  Invalid ID.")
        return
    if not confirm("  Confirm deletion of student ID " + str(sid) + "? (yes/no): "):
        print("  Deletion cancelled.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM students WHERE id = %s", (sid,))
        if cur.rowcount == 0:
            print("  No student found with that ID.")
        else:
            conn.commit()
            log_audit("DELETE_STUDENT", "id=" + str(sid))
            print("  Student deleted.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def view_own_record():
    print("\n-- My Record --")
    sid = current_user.get("student_id")
    if not sid:
        print("  No student record linked to your account.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, name, department, marks, enrolled_at FROM students WHERE id = %s", (sid,))
        row = cur.fetchone()
        if row:
            print_table(["ID", "Name", "Department", "Marks", "Enrolled At"], [row])
        else:
            print("  Record not found.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


# ============================
#  ANALYTICS
# ============================

def dashboard():
    print("\n" + "=" * 60)
    print("   ANALYTICS DASHBOARD")
    print("=" * 60)
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*), ROUND(AVG(marks),2), MAX(marks), MIN(marks) FROM students")
        total, avg, high, low = cur.fetchone()
        print("  Total Students : " + str(total))
        print("  Average Marks  : " + str(avg))
        print("  Highest Marks  : " + str(high))
        print("  Lowest Marks   : " + str(low))

        print("\n  Grade Distribution:")
        cur.execute("""
            SELECT
                SUM(CASE WHEN marks = 100 THEN 1 ELSE 0 END),
                SUM(CASE WHEN marks >= 90 AND marks < 100 THEN 1 ELSE 0 END),
                SUM(CASE WHEN marks >= 75 AND marks < 90 THEN 1 ELSE 0 END),
                SUM(CASE WHEN marks >= 60 AND marks < 75 THEN 1 ELSE 0 END),
                SUM(CASE WHEN marks >= 50 AND marks < 60 THEN 1 ELSE 0 END),
                SUM(CASE WHEN marks >= 40 AND marks < 50 THEN 1 ELSE 0 END),
                SUM(CASE WHEN marks < 40 THEN 1 ELSE 0 END)
            FROM students
        """)
        dist = cur.fetchone()
        labels = ["O (100)", "A+ (90-99)", "A (75-89)", "B+ (60-74)", "B (50-59)", "C (40-49)", "F (<40)"]
        for label, count in zip(labels, dist):
            bar = "#" * int((count or 0))
            print("    " + label.ljust(12) + ": " + str(count or 0).rjust(4) + "  " + bar)

        print("\n  Department-wise Summary:")
        cur.execute("""
            SELECT department, COUNT(*), ROUND(AVG(marks),2), MAX(marks), MIN(marks)
            FROM students GROUP BY department ORDER BY AVG(marks) DESC
        """)
        rows = cur.fetchall()
        print_table(["Department", "Students", "Avg", "Highest", "Lowest"], rows)

    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def marks_distribution():
    print("\n-- Marks Distribution Report --")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT
                CASE
                    WHEN marks = 100 THEN 'O (100)'
                    WHEN marks >= 90 THEN 'A+ (90-99)'
                    WHEN marks >= 75 THEN 'A (75-89)'
                    WHEN marks >= 60 THEN 'B+ (60-74)'
                    WHEN marks >= 50 THEN 'B (50-59)'
                    WHEN marks >= 40 THEN 'C (40-49)'
                    ELSE 'F (<40)'
                END AS grade,
                COUNT(*) AS count
            FROM students
            GROUP BY grade
            ORDER BY MIN(marks) DESC
        """)
        rows = cur.fetchall()
        print_table(["Grade Band", "Student Count"], rows)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def show_top_performers():
    print("\n-- Top 3 Performers --")
    try:
        conn = get_connection()
        cur = conn.cursor()

        # Overall top 3
        print("\n  [ Overall Top 3 ]")
        cur.execute("SELECT id, name, department, marks FROM students ORDER BY marks DESC LIMIT 3")
        rows = cur.fetchall()
        print_table(["ID", "Name", "Department", "Marks"], rows)

        # Department-wise top 3
        cur.execute("SELECT DISTINCT department FROM students ORDER BY department")
        departments = [r[0] for r in cur.fetchall()]

        for dept in departments:
            print("\n  [ " + dept + " - Top 3 ]")
            cur.execute(
                "SELECT id, name, department, marks FROM students WHERE department = %s ORDER BY marks DESC LIMIT 3",
                (dept,)
            )
            dept_rows = cur.fetchall()
            print_table(["ID", "Name", "Department", "Marks"], dept_rows)

    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def dept_leaderboard():
    print("\n-- Department Leaderboard --")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT department, ROUND(AVG(marks),2) AS avg_marks, COUNT(*) AS students
            FROM students GROUP BY department ORDER BY avg_marks DESC
        """)
        rows = cur.fetchall()
        print_table(["Department", "Avg Marks", "Students"], rows)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def add_bonus_marks():
    print("\n-- Add Bonus Marks --")
    dept = input("  Department: ").strip()
    try:
        bonus = float(input("  Bonus marks to add: ").strip())
        if bonus < 0:
            print("  [!] Bonus must be non-negative.")
            return
    except ValueError:
        print("  [!] Invalid number.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "UPDATE students SET marks = LEAST(marks + %s, 100) WHERE LOWER(department) = LOWER(%s)",
            (bonus, dept)
        )
        conn.commit()
        affected = cur.rowcount
        log_audit("ADD_BONUS", "dept=" + dept + " bonus=" + str(bonus))
        print("  Bonus added to " + str(affected) + " student(s) in '" + dept + "'.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def export_high_performers():
    print("\n-- Export High Performers to CSV --")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT AVG(marks) FROM students")
        avg_row = cur.fetchone()
        if not avg_row or avg_row[0] is None:
            print("  No student data available.")
            return
        avg_marks = float(avg_row[0])
        cur.execute(
            "SELECT id, name, department, marks, enrolled_at FROM students WHERE marks > %s ORDER BY marks DESC",
            (avg_marks,)
        )
        rows = cur.fetchall()
        if not rows:
            print("  No students above average.")
            return
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = "high_performers_" + timestamp + ".csv"
        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Name", "Department", "Marks", "Enrolled At"])
            writer.writerows(rows)
        log_audit("EXPORT_CSV", "file=" + filename)
        print("  Exported " + str(len(rows)) + " student(s) to '" + filename + "'")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


# ============================
#  USER MANAGEMENT
# ============================

def create_user():
    print("\n-- Create User Account --")
    username = input("  Username : ").strip()
    password = getpass.getpass("  Password : ")
    pwd_hash = hash_password(password)
    print("  Role options:  admin | faculty | student")
    role = input("  Role     : ").strip().lower()
    if role not in ("admin", "faculty", "student"):
        print("  Invalid role.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, password_hash, role, is_active, created_at) VALUES (%s, %s, %s, 1, %s)",
            (username, pwd_hash, role, datetime.datetime.now())
        )
        conn.commit()
        new_uid = cur.lastrowid
        log_audit("CREATE_USER", "username=" + username + " role=" + role)
        print("  User '" + username + "' created (ID " + str(new_uid) + ").")

        if role == "student":
            while True:
                name = input("  Student full name   : ").strip()
                if not name:
                    print("  [!] Name cannot be empty.")
                elif any(char.isdigit() for char in name):
                    print("  [!] Name cannot contain numbers.")
                else:
                    break
            while True:
                dept = input("  Department          : ").strip()
                if not dept:
                    print("  [!] Department cannot be empty.")
                elif any(char.isdigit() for char in dept):
                    print("  [!] Department cannot contain numbers.")
                else:
                    break
            while True:
                try:
                    marks = float(input("  Initial marks (0-100): ").strip())
                    if 0 <= marks <= 100:
                        break
                    print("  [!] Marks must be between 0 and 100.")
                except ValueError:
                    print("  [!] Please enter a numeric value.")
            cur.execute(
                "INSERT INTO students (name, department, marks, user_id, enrolled_at) VALUES (%s, %s, %s, %s, %s)",
                (name, dept, marks, new_uid, datetime.datetime.now())
            )
            conn.commit()
            print("  Student record created for '" + name + "'.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def list_users():
    print("\n-- User List --")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, username, role, IF(is_active, 'Active', 'Disabled') AS status, created_at FROM users ORDER BY id"
        )
        rows = cur.fetchall()
        print_table(["ID", "Username", "Role", "Status", "Created At"], rows)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def toggle_user():
    print("\n-- Toggle User Account --")
    list_users()
    try:
        uid = int(input("  User ID to toggle: ").strip())
    except ValueError:
        print("  Invalid ID.")
        return
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE users SET is_active = NOT is_active WHERE id = %s", (uid,))
        if cur.rowcount == 0:
            print("  No user found with that ID.")
        else:
            conn.commit()
            cur.execute("SELECT is_active, username FROM users WHERE id = %s", (uid,))
            row = cur.fetchone()
            new_status = "Active" if row[0] else "Disabled"
            log_audit("TOGGLE_USER", "id=" + str(uid) + " status=" + new_status)
            print("  User '" + row[1] + "' is now " + new_status + ".")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def create_mysql_users():
    print("\n-- Create MySQL Application Users --")
    admin_pwd = getpass.getpass("  Password for spa_admin   : ")
    faculty_pwd = getpass.getpass("  Password for spa_faculty : ")
    student_pwd = getpass.getpass("  Password for spa_student : ")
    statements = [
        "DROP USER IF EXISTS 'spa_admin'@'localhost'",
        "DROP USER IF EXISTS 'spa_faculty'@'localhost'",
        "DROP USER IF EXISTS 'spa_student'@'localhost'",
        "CREATE USER 'spa_admin'@'localhost' IDENTIFIED BY '" + admin_pwd + "'",
        "CREATE USER 'spa_faculty'@'localhost' IDENTIFIED BY '" + faculty_pwd + "'",
        "CREATE USER 'spa_student'@'localhost' IDENTIFIED BY '" + student_pwd + "'",
        "GRANT ALL PRIVILEGES ON spa_db.* TO 'spa_admin'@'localhost'",
        "GRANT SELECT, INSERT, UPDATE ON spa_db.students TO 'spa_faculty'@'localhost'",
        "GRANT SELECT ON spa_db.users TO 'spa_faculty'@'localhost'",
        "GRANT SELECT ON spa_db.audit_log TO 'spa_faculty'@'localhost'",
        "GRANT SELECT ON spa_db.students TO 'spa_student'@'localhost'",
        "FLUSH PRIVILEGES",
    ]
    try:
        conn = get_connection()
        cur = conn.cursor()
        for stmt in statements:
            cur.execute(stmt)
        conn.commit()
        log_audit("CREATE_MYSQL_USERS", "spa_admin, spa_faculty, spa_student created")
        print("  MySQL application users created successfully.")
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


def view_audit_log():
    print("\n-- Audit Log (last 20 entries) --")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT al.id, u.username, al.action, al.details, al.timestamp
            FROM audit_log al
            LEFT JOIN users u ON al.user_id = u.id
            ORDER BY al.timestamp DESC LIMIT 20
        """)
        rows = cur.fetchall()
        print_table(["Log ID", "Username", "Action", "Details", "Timestamp"], rows)
    except Exception as e:
        print("  [error]", e)
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


# ============================
#  MENUS
# ============================

def menu_admin():
    options = {
        "1":  ("Dashboard / Analytics",       dashboard),
        "2":  ("Add Student",                  add_student),
        "3":  ("View All Students",            view_students),
        "4":  ("Search by Department",         search_by_dept),
        "5":  ("Search by ID",                 search_by_id),
        "6":  ("Search by Marks",              search_by_marks),
        "7":  ("Update Student",               update_student),
        "8":  ("Delete Student",               delete_student),
        "9":  ("Marks Distribution",           marks_distribution),
        "10": ("Top 3 Performers",             show_top_performers),
        "11": ("Department Leaderboard",       dept_leaderboard),
        "12": ("Add Bonus Marks",              add_bonus_marks),
        "13": ("Export High Performers (CSV)", export_high_performers),
        "14": ("Create / Manage Users",        create_user),
        "15": ("List All Users",               list_users),
        "16": ("Toggle User Account",          toggle_user),
        "17": ("Create MySQL App Users",       create_mysql_users),
        "18": ("View Audit Log",               view_audit_log),
        "19": ("Change Password",              change_password),
        "0":  ("Logout",                       None),
        "E":  ("Exit",                          None),
    }
    _run_menu("ADMIN", options)


def menu_faculty():
    options = {
        "1":  ("Dashboard / Analytics",       dashboard),
        "2":  ("Add Student",                  add_student),
        "3":  ("View All Students",            view_students),
        "4":  ("Search by Department",         search_by_dept),
        "5":  ("Search by ID",                 search_by_id),
        "6":  ("Search by Marks",              search_by_marks),
        "7":  ("Update Student",               update_student),
        "8":  ("Marks Distribution",           marks_distribution),
        "9":  ("Top 3 Performers",             show_top_performers),
        "10": ("Department Leaderboard",       dept_leaderboard),
        "11": ("Add Bonus Marks",              add_bonus_marks),
        "12": ("Export High Performers (CSV)", export_high_performers),
        "13": ("Change Password",              change_password),
        "0":  ("Logout",                       None),
        "E":  ("Exit",                          None),
    }
    _run_menu("FACULTY", options)


def menu_student():
    options = {
        "1": ("View My Record",         view_own_record),
        "2": ("Top 3 Performers",       show_top_performers),
        "3": ("Department Leaderboard", dept_leaderboard),
        "4": ("Marks Distribution",     marks_distribution),
        "5": ("Change Password",        change_password),
        "0": ("Logout",                 None),
        "E": ("Exit",                   None),
    }
    _run_menu("STUDENT", options)


def _run_menu(role_label, options):
    while True:
        print("\n" + "=" * 50)
        print("   " + role_label + " MENU  |  " + str(current_user["username"]))
        print("=" * 50)
        for key, (label, _) in options.items():
            print("  [" + key.rjust(2) + "] " + label)
        choice = input("\n  Enter choice: ").strip().upper()
        if choice not in options and choice.lower() not in options:
            print("  Invalid choice -- try again.")
            continue
        # Normalise: student menu uses lowercase "0"/"E", others too
        if choice not in options:
            choice = choice.lower()
        label, func = options[choice]
        if choice == "E":
            logout()
            print("  Goodbye!")
            import sys; sys.exit(0)
        if choice == "0":
            logout()
            break
        func()
        input("\n  Press Enter to continue...")


# ============================
#  ENTRY POINT
# ============================

def main():
    while True:
        if not login():
            break
        role = current_user["role"]
        if role == "admin":
            menu_admin()
        elif role == "faculty":
            menu_faculty()
        elif role == "student":
            menu_student()
        else:
            print("  [error] Unknown role.")
            break


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("\n  ERROR:", e)
        import traceback
        traceback.print_exc()
