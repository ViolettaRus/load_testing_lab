from locust import HttpUser, task, between
import random


class ReaderUser(HttpUser):
    """
    Пользователь-читатель: выполняет операции чтения данных
    Не менее 5 задач:
    1. Проверка здоровья системы
    2. Получение списка всех постов
    3. Получение конкретного поста по ID
    4. Получение статистики
    5. Получение базовой информации API
    6. Повторная проверка здоровья (для мониторинга)
    7. Получение первого поста из списка
    """
    wait_time = between(1, 3)  # Пауза между задачами 1-3 секунды
    
    def on_start(self):
        """Инициализация: получаем список постов для последующих операций"""
        response = self.client.get("/api/posts")
        if response.status_code == 200:
            posts = response.json()
            if posts:
                self.post_ids = [post["id"] for post in posts]
            else:
                self.post_ids = []  # Нет постов
        else:
            self.post_ids = []
    
    @task(3)
    def check_health(self):
        """Задача 1: Проверка здоровья системы"""
        self.client.get("/api/health", name="Health Check")
    
    @task(5)
    def get_all_posts(self):
        """Задача 2: Получение списка всех постов"""
        self.client.get("/api/posts", name="Get All Posts")
    
    @task(4)
    def get_post_by_id(self):
        """Задача 3: Получение конкретного поста по ID"""
        # Обновляем список постов периодически (каждые 10 запросов)
        if not hasattr(self, 'request_count'):
            self.request_count = 0
        self.request_count += 1
        
        if not hasattr(self, 'post_ids') or not self.post_ids or self.request_count % 10 == 0:
            response = self.client.get("/api/posts")
            if response.status_code == 200:
                posts = response.json()
                if posts:
                    self.post_ids = [post["id"] for post in posts]
        
        if hasattr(self, 'post_ids') and self.post_ids:
            post_id = random.choice(self.post_ids)
            response = self.client.get(f"/api/posts/{post_id}", name="Get Post by ID")
            # Если пост не найден, обновляем список
            if response.status_code == 404:
                response = self.client.get("/api/posts")
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        self.post_ids = [post["id"] for post in posts]
    
    @task(2)
    def get_stats(self):
        """Задача 4: Получение статистики"""
        self.client.get("/api/stats", name="Get Statistics")
    
    @task(1)
    def get_api_info(self):
        """Задача 5: Получение базовой информации API"""
        self.client.get("/api", name="Get API Info")
    
    @task(2)
    def check_health_again(self):
        """Задача 6: Повторная проверка здоровья (мониторинг состояния)"""
        self.client.get("/api/health", name="Health Check (Monitor)")
    
    @task(3)
    def get_first_post(self):
        """Задача 7: Получение первого поста из списка"""
        # Обновляем список постов если нужно
        if not hasattr(self, 'post_ids') or not self.post_ids:
            response = self.client.get("/api/posts")
            if response.status_code == 200:
                posts = response.json()
                if posts:
                    self.post_ids = [post["id"] for post in posts]
        if hasattr(self, 'post_ids') and self.post_ids:
            # Получаем актуальный список для первого поста
            response = self.client.get("/api/posts")
            if response.status_code == 200:
                posts = response.json()
                if posts:
                    first_post_id = posts[0]["id"]
                    self.client.get(f"/api/posts/{first_post_id}", name="Get First Post")


class AuthorUser(HttpUser):
    wait_time = between(2, 5)  # Пауза между задачами 2-5 секунд (операции записи требуют больше времени)
    
    def on_start(self):
        """Инициализация: получаем список постов для последующих операций"""
        response = self.client.get("/api/posts")
        if response.status_code == 200:
            posts = response.json()
            if posts:
                self.post_ids = [post["id"] for post in posts]
            else:
                self.post_ids = []
        else:
            self.post_ids = []
        self.created_posts = []  # Список созданных постов для очистки
    
    @task(2)
    def check_health(self):
        """Задача 1: Проверка здоровья системы"""
        self.client.get("/api/health", name="Health Check")
    
    @task(5)
    def create_post(self):
        """Задача 2: Создание нового поста"""
        post_data = {
            "title": f"Test Post {random.randint(1000, 9999)}",
            "content": f"Content for test post created during load testing. Random: {random.randint(1, 1000)}"
        }
        response = self.client.post("/api/posts", json=post_data, name="Create Post")
        if response.status_code == 201:
            post = response.json()
            if "id" in post:
                self.created_posts.append(post["id"])
                if not hasattr(self, 'post_ids'):
                    self.post_ids = []
                self.post_ids.append(post["id"])
    
    @task(3)
    def update_post(self):
        """Задача 3: Обновление существующего поста"""
        # Обновляем список постов если нужно
        if not hasattr(self, 'post_ids') or not self.post_ids:
            response = self.client.get("/api/posts")
            if response.status_code == 200:
                posts = response.json()
                if posts:
                    self.post_ids = [post["id"] for post in posts]
        if hasattr(self, 'post_ids') and self.post_ids:
            post_id = random.choice(self.post_ids)
            update_data = {
                "title": f"Updated Post {random.randint(1000, 9999)}",
                "content": f"Updated content. Random: {random.randint(1, 1000)}"
            }
            response = self.client.put(f"/api/posts/{post_id}", json=update_data, name="Update Post")
            # Если пост не найден, обновляем список
            if response.status_code == 404:
                response = self.client.get("/api/posts")
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        self.post_ids = [post["id"] for post in posts]
    
    @task(4)
    def get_post_by_id(self):
        """Задача 4: Получение поста по ID"""
        # Обновляем список постов если нужно
        if not hasattr(self, 'post_ids') or not self.post_ids:
            response = self.client.get("/api/posts")
            if response.status_code == 200:
                posts = response.json()
                if posts:
                    self.post_ids = [post["id"] for post in posts]
        if hasattr(self, 'post_ids') and self.post_ids:
            post_id = random.choice(self.post_ids)
            response = self.client.get(f"/api/posts/{post_id}", name="Get Post by ID")
            # Если пост не найден, обновляем список
            if response.status_code == 404:
                response = self.client.get("/api/posts")
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        self.post_ids = [post["id"] for post in posts]
    
    @task(1)
    def delete_post(self):
        """Задача 5: Удаление поста (только созданных этим пользователем)"""
        if hasattr(self, 'created_posts') and self.created_posts:
            post_id = self.created_posts.pop(0)  # Удаляем первый созданный
            self.client.delete(f"/api/posts/{post_id}", name="Delete Post")
            if hasattr(self, 'post_ids') and post_id in self.post_ids:
                self.post_ids.remove(post_id)
    
    @task(2)
    def get_all_posts(self):
        """Задача 6: Получение списка всех постов (для проверки созданных)"""
        self.client.get("/api/posts", name="Get All Posts (Author)")
    
    @task(1)
    def get_stats(self):
        """Задача 7: Получение статистики (для мониторинга)"""
        self.client.get("/api/stats", name="Get Statistics (Author)")

