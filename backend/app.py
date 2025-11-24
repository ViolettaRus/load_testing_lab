from flask import Flask, jsonify
import psycopg2
import os
import socket
from datetime import datetime

app = Flask(__name__)

# Конфигурация из переменных окружения
DB_HOST = os.getenv('DB_HOST', 'db')
DB_NAME = os.getenv('DB_NAME', 'postgres')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASS = os.getenv('DB_PASS', 'password')

def get_db_connection():
    conn = psycopg2.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )
    return conn

def init_database():
    """Инициализация базы данных при первом запуске"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        # Создаем таблицу если она не существует
        cur.execute('''
            CREATE TABLE IF NOT EXISTS posts (
                id SERIAL PRIMARY KEY,
                title VARCHAR(100) NOT NULL,
                content TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Добавляем тестовые данные
        cur.execute('SELECT COUNT(*) FROM posts')
        count = cur.fetchone()[0]
        if count == 0:
            cur.execute('''
                INSERT INTO posts (title, content) VALUES
                ('Первая запись', 'Это содержимое первой записи блога'),
                ('Тест балансировки', 'Эта запись используется для тестирования балансировщика нагрузки')
            ''')
        conn.commit()
        cur.close()
        conn.close()
        print("База данных инициализирована успешно")
    except Exception as e:
        print(f"Ошибка инициализации БД: {e}")

@app.route('/api')
def home():
    return jsonify({
        "message": "Backend API работает",
        "hostname": socket.gethostname(),
        "timestamp": datetime.now().isoformat()
    })

@app.route('/api/health')
def health():
    return jsonify({
        "status": "OK",
        "service": "backend",
        "container_id": socket.gethostname(),
        "architecture": "ARM64",
        "timestamp": datetime.now().isoformat()
    })

@app.route('/api/posts')
def get_posts():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('SELECT id, title, content, created_at FROM posts ORDER BY created_at DESC;')
        posts = cur.fetchall()
        cur.close()
        conn.close()
        return jsonify([{
            "id": p[0], 
            "title": p[1], 
            "content": p[2],
            "created_at": p[3].isoformat() if p[3] else None,
            "served_by": socket.gethostname()
        } for p in posts])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Инициализация БД при запуске
if __name__ == '__main__':
    print("Инициализация базы данных...")
    init_database()
    print("Запуск Flask приложения...")
    app.run(host='0.0.0.0', port=5000, debug=True)