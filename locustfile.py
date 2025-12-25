from locust import HttpUser, task, between
import random
import time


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
    wait_time = between(3, 6)  # Пауза между задачами 3-6 секунд (увеличено для снижения нагрузки)
    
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
    
    @task(5)
    def check_health(self):
        """Задача 1: Проверка здоровья системы"""
        with self.client.get("/api/health", name="Health Check", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Health check failed: {response.status_code}")
                time.sleep(0.5)  # Пауза при ошибке
    
    @task(5)
    def get_all_posts(self):
        """Задача 2: Получение списка всех постов"""
        with self.client.get("/api/posts", name="Get All Posts", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Get all posts failed: {response.status_code}")
                time.sleep(1.0)  # Пауза при ошибке
    
    @task(4)
    def get_post_by_id(self):
        """Задача 3: Получение конкретного поста по ID"""
        # Обновляем список постов периодически (каждые 10 запросов)
        if not hasattr(self, 'request_count'):
            self.request_count = 0
        self.request_count += 1
        
        if not hasattr(self, 'post_ids') or not self.post_ids or self.request_count % 10 == 0:
            with self.client.get("/api/posts", catch_response=True) as response:
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        self.post_ids = [post["id"] for post in posts]
        
        if hasattr(self, 'post_ids') and self.post_ids:
            post_id = random.choice(self.post_ids)
            with self.client.get(f"/api/posts/{post_id}", name="Get Post by ID", catch_response=True) as response:
                if response.status_code == 404:
                    response.failure(f"Post {post_id} not found")
                    # Обновляем список постов
                    update_response = self.client.get("/api/posts", catch_response=True)
                    if update_response.status_code == 200:
                        posts = update_response.json()
                        if posts:
                            self.post_ids = [post["id"] for post in posts]
                elif response.status_code != 200:
                    response.failure(f"Get post failed: {response.status_code}")
                    time.sleep(1.0)  # Пауза при ошибке
    
    @task(2)
    def get_stats(self):
        """Задача 4: Получение статистики"""
        with self.client.get("/api/stats", name="Get Statistics", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Get stats failed: {response.status_code}")
                time.sleep(0.5)  # Пауза при ошибке
    
    @task(3)
    def get_api_info(self):
        """Задача 5: Получение базовой информации API"""
        with self.client.get("/api", name="Get API Info", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Get API info failed: {response.status_code}")
                time.sleep(0.5)  # Пауза при ошибке
    
    @task(4)
    def check_health_again(self):
        """Задача 6: Повторная проверка здоровья (мониторинг состояния)"""
        with self.client.get("/api/health", name="Health Check (Monitor)", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Health check failed: {response.status_code}")
                time.sleep(0.5)  # Пауза при ошибке
    
    @task(3)
    def get_first_post(self):
        """Задача 7: Получение первого поста из списка"""
        # Обновляем список постов если нужно
        if not hasattr(self, 'post_ids') or not self.post_ids:
            with self.client.get("/api/posts", catch_response=True) as response:
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        self.post_ids = [post["id"] for post in posts]
        if hasattr(self, 'post_ids') and self.post_ids:
            # Получаем актуальный список для первого поста
            with self.client.get("/api/posts", catch_response=True) as response:
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        first_post_id = posts[0]["id"]
                        with self.client.get(f"/api/posts/{first_post_id}", name="Get First Post", catch_response=True) as get_response:
                            if get_response.status_code != 200:
                                get_response.failure(f"Get first post failed: {get_response.status_code}")
                                time.sleep(1.0)  # Пауза при ошибке


class AuthorUser(HttpUser):
    wait_time = between(4, 8)  # Пауза между задачами 4-8 секунд (увеличено для снижения нагрузки)
    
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
    
    @task(4)
    def check_health(self):
        """Задача 1: Проверка здоровья системы"""
        with self.client.get("/api/health", name="Health Check", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Health check failed: {response.status_code}")
    
    @task(5)
    def create_post(self):
        """Задача 2: Создание нового поста"""
        post_data = {
            "title": f"Test Post {random.randint(1000, 9999)}",
            "content": f"Content for test post created during load testing. Random: {random.randint(1, 1000)}"
        }
        with self.client.post("/api/posts", json=post_data, name="Create Post", catch_response=True) as response:
            if response.status_code == 201:
                post = response.json()
                if "id" in post:
                    self.created_posts.append(post["id"])
                    if not hasattr(self, 'post_ids'):
                        self.post_ids = []
                    self.post_ids.append(post["id"])
            else:
                response.failure(f"Create post failed: {response.status_code}")
                time.sleep(1.0)  # Пауза при ошибке
    
    @task(3)
    def update_post(self):
        """Задача 3: Обновление существующего поста"""
        # Обновляем список постов если нужно
        if not hasattr(self, 'post_ids') or not self.post_ids:
            with self.client.get("/api/posts", catch_response=True) as response:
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
            with self.client.put(f"/api/posts/{post_id}", json=update_data, name="Update Post", catch_response=True) as response:
                if response.status_code == 404:
                    response.failure(f"Post {post_id} not found for update")
                    # Обновляем список постов
                    update_response = self.client.get("/api/posts", catch_response=True)
                    if update_response.status_code == 200:
                        posts = update_response.json()
                        if posts:
                            self.post_ids = [post["id"] for post in posts]
                elif response.status_code != 200:
                    response.failure(f"Update post failed: {response.status_code}")
                    time.sleep(1.0)  # Пауза при ошибке
    
    @task(4)
    def get_post_by_id(self):
        """Задача 4: Получение поста по ID"""
        # Обновляем список постов если нужно
        if not hasattr(self, 'post_ids') or not self.post_ids:
            with self.client.get("/api/posts", catch_response=True) as response:
                if response.status_code == 200:
                    posts = response.json()
                    if posts:
                        self.post_ids = [post["id"] for post in posts]
        if hasattr(self, 'post_ids') and self.post_ids:
            post_id = random.choice(self.post_ids)
            with self.client.get(f"/api/posts/{post_id}", name="Get Post by ID", catch_response=True) as response:
                if response.status_code == 404:
                    response.failure(f"Post {post_id} not found")
                    # Обновляем список постов
                    update_response = self.client.get("/api/posts", catch_response=True)
                    if update_response.status_code == 200:
                        posts = update_response.json()
                        if posts:
                            self.post_ids = [post["id"] for post in posts]
                elif response.status_code != 200:
                    response.failure(f"Get post failed: {response.status_code}")
                    time.sleep(1.0)  # Пауза при ошибке
    
    @task(1)
    def delete_post(self):
        """Задача 5: Удаление поста (только созданных этим пользователем)"""
        if hasattr(self, 'created_posts') and self.created_posts:
            post_id = self.created_posts.pop(0)  # Удаляем первый созданный
            with self.client.delete(f"/api/posts/{post_id}", name="Delete Post", catch_response=True) as response:
                if response.status_code == 204:
                    if hasattr(self, 'post_ids') and post_id in self.post_ids:
                        self.post_ids.remove(post_id)
                elif response.status_code == 404:
                    response.failure(f"Post {post_id} not found for deletion")
                else:
                    response.failure(f"Delete post failed: {response.status_code}")
                    time.sleep(1.0)  # Пауза при ошибке
    
    @task(2)
    def get_all_posts(self):
        """Задача 6: Получение списка всех постов (для проверки созданных)"""
        with self.client.get("/api/posts", name="Get All Posts (Author)", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Get all posts failed: {response.status_code}")
                time.sleep(1.0)  # Пауза при ошибке
    
    @task(1)
    def get_stats(self):
        """Задача 7: Получение статистики (для мониторинга)"""
        with self.client.get("/api/stats", name="Get Statistics (Author)", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"Get stats failed: {response.status_code}")
                time.sleep(0.5)  # Пауза при ошибке
