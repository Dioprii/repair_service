import psycopg2
from psycopg2 import Error
from config import Config

def init_database():
    """Инициализация базы данных - создание таблиц и администратора"""
    try:
        conn = psycopg2.connect(**Config.get_db_config())
        cur = conn.cursor()
        
        print("🔧 Инициализация базы данных...")
        
        # 1. Создаем таблицу пользователей
        print("📋 Создаем таблицу пользователей...")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS public."Пользователи" (
                "id_пользователя" SERIAL PRIMARY KEY,
                "логин" VARCHAR(50) UNIQUE NOT NULL,
                "пароль" VARCHAR(255) NOT NULL,
                "email" VARCHAR(100),
                "роль" VARCHAR(20) NOT NULL CHECK ("роль" IN ('клиент', 'подрядчик', 'администратор')),
                "id_клиента" INTEGER REFERENCES public."Клиент"("id_клиента") ON DELETE CASCADE,
                "id_подрядчика" INTEGER REFERENCES public."Подрядчик"("id_подрядчика") ON DELETE CASCADE,
                "дата_регистрации" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                "активен" BOOLEAN DEFAULT TRUE
            );
        """)
        
        # 2. Добавляем готового администратора (пароль: admin123)
        print("👑 Добавляем администратора...")
        cur.execute("""
            INSERT INTO public."Пользователи" ("логин", "пароль", "email", "роль") 
            VALUES (
                'admin', 
                '8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918',  -- SHA256 хеш от 'admin123'
                'admin@ремонт-сервис.ру', 
                'администратор'
            ) ON CONFLICT (логин) DO NOTHING;
        """)
        
        # 3. Создаем индексы для быстрого поиска
        print("⚡ Создаем индексы...")
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_пользователи_логин 
            ON public."Пользователи"("логин");
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_пользователи_роль 
            ON public."Пользователи"("роль");
        """)
        
        conn.commit()
        
        # 4. Проверяем, что администратор добавлен
        print("🔍 Проверяем создание администратора...")
        cur.execute("SELECT * FROM public.\"Пользователи\" WHERE \"логин\" = 'admin';")
        admin = cur.fetchone()
        
        if admin:
            print(f"✅ Администратор успешно создан:")
            print(f"   Логин: {admin[1]}")
            print(f"   Роль: {admin[4]}")
            print(f"   Email: {admin[3]}")
        else:
            print("❌ Администратор не создан!")
        
        # 5. Показываем всех пользователей
        cur.execute("SELECT COUNT(*) FROM public.\"Пользователи\";")
        user_count = cur.fetchone()[0]
        print(f"📊 Всего пользователей в системе: {user_count}")
        
        cur.close()
        conn.close()
        
        print("🎉 Инициализация базы данных завершена!")
        
    except Error as e:
        print(f"❌ Ошибка при инициализации базы данных: {e}")
        if conn:
            conn.rollback()
        raise e

def check_tables():
    """Проверка существования всех необходимых таблиц"""
    try:
        conn = psycopg2.connect(**Config.get_db_config())
        cur = conn.cursor()
        
        # Проверяем существование таблиц
        tables = ['Клиент', 'Подрядчик', 'Запрос', 'Договор', 'Пользователи']
        
        for table in tables:
            cur.execute(f"SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = '{table}');")
            exists = cur.fetchone()[0]
            print(f"Таблица '{table}': {'✅ Существует' if exists else '❌ Отсутствует'}")
        
        cur.close()
        conn.close()
        
    except Error as e:
        print(f"Ошибка при проверке таблиц: {e}")

if __name__ == "__main__":
    print("=" * 70)
    print("🛠️  ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ РЕМОНТНОГО СЕРВИСА")
    print("=" * 70)
    
    check_tables()
    init_database()