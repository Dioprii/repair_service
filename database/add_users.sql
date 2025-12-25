-- Таблица пользователей
CREATE TABLE IF NOT EXISTS public."Пользователи" (
    "id_пользователя" SERIAL PRIMARY KEY,
    "логин" VARCHAR(50) UNIQUE NOT NULL,
    "пароль" VARCHAR(255) NOT NULL,
    "email" VARCHAR(100) UNIQUE,
    "роль" VARCHAR(20) NOT NULL CHECK ("роль" IN ('клиент', 'подрядчик', 'администратор')),
    "id_клиента" INTEGER REFERENCES public."Клиент"("id_клиента") ON DELETE CASCADE,
    "id_подрядчика" INTEGER REFERENCES public."Подрядчик"("id_подрядчика") ON DELETE CASCADE,
    "дата_регистрации" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "активен" BOOLEAN DEFAULT TRUE
);

-- Добавляем тестовых пользователей
-- Администратор
INSERT INTO public."Пользователи" ("логин", "пароль", "email", "роль") 
VALUES ('admin', 'scrypt:32768:8:1$kE0QZ2qG$4f1d13d7a9c8b6e5a3c2d1b0a9f8e7d6c5b4a3c2d1b0a9f8e7d6c5b4a3c2d1b0', 'admin@repair.ru', 'администратор');

-- Пример клиента (привязываем к существующему клиенту с ID 1)
INSERT INTO public."Пользователи" ("логин", "пароль", "email", "роль", "id_клиента") 
VALUES ('client1', 'scrypt:32768:8:1$kE0QZ2qG$4f1d13d7a9c8b6e5a3c2d1b0a9f8e7d6c5b4a3c2d1b0a9f8e7d6c5b4a3c2d1b0', 'client1@mail.ru', 'клиент', 1);

-- Пример подрядчика (привязываем к существующему подрядчику с ID 1)
INSERT INTO public."Пользователи" ("логин", "пароль", "email", "роль", "id_подрядчика") 
VALUES ('contractor1', 'scrypt:32768:8:1$kE0QZ2qG$4f1d13d7a9c8b6e5a3c2d1b0a9f8e7d6c5b4a3c2d1b0a9f8e7d6c5b4a3c2d1b0', 'contractor1@mail.ru', 'подрядчик', 1);

-- Индекс для быстрого поиска по логину
CREATE INDEX idx_пользователи_логин ON public."Пользователи"("логин");

-- Индекс для поиска по роли
CREATE INDEX idx_пользователи_роль ON public."Пользователи"("роль");