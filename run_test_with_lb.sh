#!/bin/bash
# Скрипт для запуска нагрузочного тестирования С балансировщиком

echo "=========================================="
echo "Нагрузочное тестирование С балансировщиком"
echo "=========================================="
echo ""

# Проверка, что приложение запущено
if ! docker compose ps | grep -q "backend_lb.*Up"; then
    echo "ОШИБКА: Приложение не запущено. Запустите: docker compose up -d --scale backend=2"
    exit 1
fi

# URL для тестирования (через балансировщик)
TARGET_URL="http://localhost:8080"

echo "Целевой URL: $TARGET_URL"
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


