-- Инициализация таблицы posts и заполнение минимум 10 000 записей
CREATE TABLE IF NOT EXISTS posts (
    id SERIAL PRIMARY KEY,
    title VARCHAR(100) NOT NULL,
    content TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

DO $$
DECLARE
    existing_count integer;
    missing_count integer;
BEGIN
    SELECT COUNT(*) INTO existing_count FROM posts;
    IF existing_count < 10000 THEN
        missing_count := 10000 - existing_count;
        INSERT INTO posts (title, content)
        SELECT
            'Запись #' || g,
            'Контент для записи #' || g
        FROM generate_series(existing_count + 1, existing_count + missing_count) AS g;
    END IF;
END
$$;

