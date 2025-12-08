#!/bin/bash
# Скрипт для запуска нагрузочного тестирования БЕЗ балансировщика

echo "=========================================="
echo "Нагрузочное тестирование БЕЗ балансировщика"
echo "=========================================="
echo ""

# Остановка балансировщика и дополнительных экземпляров backend
echo "Остановка балансировщика и дополнительных экземпляров backend..."
docker compose stop backend_lb frontend
docker compose up -d --scale backend=1

# Ждем запуска одного экземпляра backend
echo "Ожидание запуска backend..."
sleep 5

# Получаем IP адрес контейнера backend
BACKEND_IP=$(docker compose exec -T backend hostname -i | tr -d '\r' | awk '{print $1}')
if [ -z "$BACKEND_IP" ]; then
    # Альтернативный способ получения IP
    BACKEND_IP=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' load_testing_lab-backend-1 2>/dev/null)
fi

if [ -z "$BACKEND_IP" ]; then
    echo "ОШИБКА: Не удалось определить IP адрес backend контейнера"
    echo "Попробуйте вручную: docker compose exec backend hostname -i"
    exit 1
fi

# URL для тестирования (напрямую к backend)
TARGET_URL="http://${BACKEND_IP}:5000"

echo "Целевой URL: $TARGET_URL (напрямую к backend, без балансировщика)"
echo "Сценарии: ReaderUser и AuthorUser"
echo ""

# Активация виртуального окружения
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Запуск Locust
echo "Запуск Locust..."
echo "Откройте браузер: http://localhost:8089"
echo ""
echo "Рекомендуемые параметры:"
echo "  - Количество пользователей: начните с 10, постепенно увеличивайте"
echo "  - Скорость появления пользователей: 2 пользователя/сек"
echo "  - Время работы: 5-10 минут"
echo ""

locust -f locustfile.py --host=$TARGET_URL --web-host=0.0.0.0 --web-port=8089


