#!/bin/bash
# Скрипт для запуска нагрузочного тестирования БЕЗ балансировщика

echo "=========================================="
echo "Нагрузочное тестирование БЕЗ балансировщика"
echo "=========================================="
echo ""

# Остановка балансировщика и дополнительных экземпляров backend
echo "Остановка балансировщика и дополнительных экземпляров backend..."
docker compose stop backend_lb frontend

# Убеждаемся, что запущен только 1 экземпляр backend
echo "Запуск только одного экземпляра backend (без балансировщика)..."
docker compose up -d --scale backend=1

# Ждем запуска одного экземпляра backend
echo "Ожидание запуска backend..."
sleep 5

# Проверка, что только 1 экземпляр backend запущен
BACKEND_COUNT=$(docker compose ps backend | grep -c "Up" || echo "0")
if [ "$BACKEND_COUNT" -ne 1 ]; then
    echo "ПРЕДУПРЕЖДЕНИЕ: Запущено $BACKEND_COUNT экземпляров backend. Должен быть только 1."
    echo "Останавливаем лишние экземпляры..."
    docker compose up -d --scale backend=1
    sleep 3
fi

# Проверка, что балансировщик остановлен
if docker compose ps | grep -q "backend_lb.*Up"; then
    echo "ОШИБКА: Балансировщик все еще запущен!"
    exit 1
fi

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
echo "Конфигурация: 1 экземпляр backend, балансировщик отключен"
echo "Сценарии: ReaderUser и AuthorUser"
echo ""
echo "⚠️  ВАЖНО: Определяйте предел производительности по RPS (Requests per Second)"
echo "   - Постепенно увеличивайте нагрузку"
echo "   - Фиксируйте максимальный RPS при стабильной работе"
echo "   - Отмечайте момент, когда RPS перестает расти"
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
echo "  - Обратите внимание на метрику 'Total Requests per Second (RPS)'"
echo ""

locust -f locustfile.py --host=$TARGET_URL --web-host=0.0.0.0 --web-port=8089


