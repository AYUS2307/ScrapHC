import sqlite3

class DatabaseManager:
    def __init__(self, db_path='legal_data.db'):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS cases (
                    diary_no TEXT PRIMARY KEY,
                    case_no TEXT,
                    case_year TEXT,
                    petitioner TEXT,
                    respondent TEXT,
                    petitioner_advocate TEXT,
                    status TEXT,
                    court_no TEXT
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    diary_no TEXT,
                    doc_type TEXT,
                    url TEXT,
                    text_content TEXT,
                    UNIQUE(diary_no, url)
                )
            ''')
            conn.commit()

    def insert_case(self, case_data):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO cases (diary_no, case_no, case_year, petitioner, respondent, petitioner_advocate, status, court_no)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                str(case_data.get('diary_no', '')), str(case_data.get('cno', '')), str(case_data.get('cyear', '')),
                str(case_data.get('pet', '')), str(case_data.get('res', '')), str(case_data.get('pet_adv', '')),
                str(case_data.get('status', '')), str(case_data.get('courtno', ''))
            ))
            conn.commit()

    def insert_document(self, diary_no, doc_type, url, text_content):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR IGNORE INTO documents (diary_no, doc_type, url, text_content)
                VALUES (?, ?, ?, ?)
            ''', (str(diary_no), str(doc_type), str(url), str(text_content)))
            cursor.execute('''
                UPDATE documents SET text_content = ? WHERE diary_no = ? AND url = ?
            ''', (str(text_content), str(diary_no), str(url)))
            conn.commit()
