from flask import Flask, jsonify, request
import psycopg2
from psycopg2 import pool
import os
import socket
from datetime import datetime
from functools import lru_cache
import time

app = Flask(__name__)

# Конфигурация из переменных окружения
DB_HOST = os.getenv('DB_HOST', 'db')
DB_NAME = os.getenv('DB_NAME', 'postgres')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASS = os.getenv('DB_PASS', 'password')

# Пул соединений к БД для оптимизации производительности
db_pool = None

def init_db_pool():
    """Инициализация пула соединений к БД"""
    global db_pool
    try:
        db_pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=3,
            maxconn=10,  # Уменьшено для одного backend
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            connect_timeout=10  # Увеличено для стабильности
        )
        print("Пул соединений к БД инициализирован")
    except Exception as e:
        print(f"Ошибка создания пула соединений: {e}")
        db_pool = None

def get_db_connection():
    """Получение соединения из пула"""
    if db_pool:
        return db_pool.getconn()
    else:
        # Fallback на прямое соединение если пул не инициализирован
        return psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASS
        )

def return_db_connection(conn):
    """Возврат соединения в пул"""
    if db_pool and conn:
        db_pool.putconn(conn)
    elif conn:
        conn.close()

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
        # Создаем индексы для оптимизации запросов
        cur.execute('CREATE INDEX IF NOT EXISTS idx_posts_created_at ON posts(created_at DESC);')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_posts_id ON posts(id);')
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

# Кэш для health check (обновляется каждые 5 секунд)
_health_cache = {"data": None, "timestamp": 0}

@app.route('/api/health')
def health():
    # Кэшируем ответ на 5 секунд для уменьшения нагрузки
    current_time = time.time()
    if current_time - _health_cache["timestamp"] < 5:
        return jsonify(_health_cache["data"])
    
    data = {
        "status": "OK",
        "service": "backend",
        "container_id": socket.gethostname(),
        "architecture": "ARM64",
        "timestamp": datetime.now().isoformat()
    }
    _health_cache["data"] = data
    _health_cache["timestamp"] = current_time
    return jsonify(data)

@app.route('/api/posts', methods=['GET', 'POST'])
def posts():
    if request.method == 'GET':
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            # Оптимизированный запрос: используем индекс по created_at
            cur.execute('SELECT id, title, content, created_at FROM posts ORDER BY created_at DESC LIMIT 1000;')
            posts = cur.fetchall()
            cur.close()
            return_db_connection(conn)
            # Оптимизированная сериализация
            result = []
            hostname = socket.gethostname()
            for p in posts:
                result.append({
                    "id": p[0], 
                    "title": p[1], 
                    "content": p[2],
                    "created_at": p[3].isoformat() if p[3] else None,
                    "served_by": hostname
                })
            return jsonify(result)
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
            return_db_connection(conn)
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
            return_db_connection(conn)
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
            # Оптимизировано: один запрос вместо двух
            cur.execute(
                'UPDATE posts SET title = %s, content = %s WHERE id = %s RETURNING id, title, content, created_at;',
                (data.get('title'), data.get('content', ''), post_id)
            )
            post = cur.fetchone()
            if not post:
                cur.close()
                return_db_connection(conn)
                return jsonify({"error": "Post not found"}), 404
            conn.commit()
            cur.close()
            return_db_connection(conn)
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
            # Оптимизировано: проверка и удаление в одном запросе
            cur.execute('DELETE FROM posts WHERE id = %s RETURNING id;', (post_id,))
            deleted = cur.fetchone()
            if not deleted:
                cur.close()
                return_db_connection(conn)
                return jsonify({"error": "Post not found"}), 404
            conn.commit()
            cur.close()
            return_db_connection(conn)
            return jsonify({"message": "Post deleted", "served_by": socket.gethostname()}), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 500

# Кэш для stats (обновляется каждые 10 секунд)
_stats_cache = {"data": None, "timestamp": 0}

@app.route('/api/stats')
def stats():
    # Кэшируем ответ на 10 секунд для уменьшения нагрузки на БД
    current_time = time.time()
    if current_time - _stats_cache["timestamp"] < 10:
        return jsonify(_stats_cache["data"])
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        # Оптимизированный запрос: один запрос вместо двух
        cur.execute('SELECT COUNT(*), MAX(created_at) FROM posts;')
        result = cur.fetchone()
        total_posts = result[0]
        latest_post = result[1]
        cur.close()
        return_db_connection(conn)
        
        data = {
            "total_posts": total_posts,
            "latest_post": latest_post.isoformat() if latest_post else None,
            "served_by": socket.gethostname(),
            "timestamp": datetime.now().isoformat()
        }
        _stats_cache["data"] = data
        _stats_cache["timestamp"] = current_time
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Инициализация БД при запуске
if __name__ == '__main__':
    print("Инициализация базы данных...")
    init_database()
    print("Инициализация пула соединений к БД...")
    init_db_pool()
    print("Запуск Flask приложения...")
    # Production режим: threading для параллельной обработки запросов
    # Увеличено количество потоков для одного backend
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True, processes=1)