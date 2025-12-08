from flask import Flask, jsonify, request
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

@app.route('/api/posts', methods=['GET', 'POST'])
def posts():
    if request.method == 'GET':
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
    elif request.method == 'POST':
        try:
            data = request.get_json()
            if not data or 'title' not in data:
                return jsonify({"error": "Title is required"}), 400
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                'INSERT INTO posts (title, content) VALUES (%s, %s) RETURNING id, title, content, created_at;',
                (data.get('title'), data.get('content', ''))
            )
            post = cur.fetchone()
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({
                "id": post[0],
                "title": post[1],
                "content": post[2],
                "created_at": post[3].isoformat() if post[3] else None,
                "served_by": socket.gethostname()
            }), 201
        except Exception as e:
            return jsonify({"error": str(e)}), 500

@app.route('/api/posts/<int:post_id>', methods=['GET', 'PUT', 'DELETE'])
def post_detail(post_id):
    if request.method == 'GET':
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('SELECT id, title, content, created_at FROM posts WHERE id = %s;', (post_id,))
            post = cur.fetchone()
            cur.close()
            conn.close()
            if not post:
                return jsonify({"error": "Post not found"}), 404
            return jsonify({
                "id": post[0],
                "title": post[1],
                "content": post[2],
                "created_at": post[3].isoformat() if post[3] else None,
                "served_by": socket.gethostname()
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    elif request.method == 'PUT':
        try:
            data = request.get_json()
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('SELECT id FROM posts WHERE id = %s;', (post_id,))
            if not cur.fetchone():
                cur.close()
                conn.close()
                return jsonify({"error": "Post not found"}), 404
            cur.execute(
                'UPDATE posts SET title = %s, content = %s WHERE id = %s RETURNING id, title, content, created_at;',
                (data.get('title'), data.get('content', ''), post_id)
            )
            post = cur.fetchone()
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({
                "id": post[0],
                "title": post[1],
                "content": post[2],
                "created_at": post[3].isoformat() if post[3] else None,
                "served_by": socket.gethostname()
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    elif request.method == 'DELETE':
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('SELECT id FROM posts WHERE id = %s;', (post_id,))
            if not cur.fetchone():
                cur.close()
                conn.close()
                return jsonify({"error": "Post not found"}), 404
            cur.execute('DELETE FROM posts WHERE id = %s;', (post_id,))
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({"message": "Post deleted", "served_by": socket.gethostname()}), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 500

@app.route('/api/stats')
def stats():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM posts;')
        total_posts = cur.fetchone()[0]
        cur.execute('SELECT MAX(created_at) FROM posts;')
        latest_post = cur.fetchone()[0]
        cur.close()
        conn.close()
        return jsonify({
            "total_posts": total_posts,
            "latest_post": latest_post.isoformat() if latest_post else None,
            "served_by": socket.gethostname(),
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Инициализация БД при запуске
if __name__ == '__main__':
    print("Инициализация базы данных...")
    init_database()
    print("Запуск Flask приложения...")
    app.run(host='0.0.0.0', port=5000, debug=True)