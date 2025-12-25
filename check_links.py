import psycopg2
from config import Config

def check_user_links():
    """Проверка связей пользователей с клиентами и подрядчиками"""
    
    print("🔗 Проверка связей пользователей")
    print("=" * 70)
    
    try:
        conn = psycopg2.connect(**Config.get_db_config())
        cur = conn.cursor()
        
        # 1. Проверяем всех пользователей
        cur.execute("""
            SELECT u."id_пользователя", u."логин", u."роль", 
                   u."id_клиента", u."id_подрядчика",
                   c."Фамилия", c."Имя",
                   p."Наименование_организации"
            FROM public."Пользователи" u
            LEFT JOIN public."Клиент" c ON u."id_клиента" = c."id_клиента"
            LEFT JOIN public."Подрядчик" p ON u."id_подрядчика" = p."id_подрядчика"
            ORDER BY u."роль", u."логин";
        """)
        
        users = cur.fetchall()
        
        print(f"👥 Всего пользователей: {len(users)}")
        print("\n📋 Список пользователей:")
        print("-" * 80)
        print(f"{'ID':<5} {'Логин':<15} {'Роль':<15} {'Клиент ID':<10} {'Подрядчик ID':<12} {'Имя/Организация':<20}")
        print("-" * 80)
        
        for user in users:
            user_id, login, role, client_id, contractor_id, last_name, first_name, company = user
            
            # Определяем связанное имя
            linked_name = ""
            if role == 'клиент' and last_name and first_name:
                linked_name = f"{last_name} {first_name}"
            elif role == 'подрядчик' and company:
                linked_name = company
            
            print(f"{user_id:<5} {login:<15} {role:<15} "
                  f"{str(client_id) if client_id else '-':<10} "
                  f"{str(contractor_id) if contractor_id else '-':<12} "
                  f"{linked_name:<20}")
        
        # 2. Проверяем пользователей без связей
        print("\n⚠️  Пользователи без связей:")
        print("-" * 80)
        
        cur.execute("""
            SELECT "id_пользователя", "логин", "роль"
            FROM public."Пользователи"
            WHERE ("роль" = 'клиент' AND "id_клиента" IS NULL)
               OR ("роль" = 'подрядчик' AND "id_подрядчика" IS NULL);
        """)
        
        unlinked_users = cur.fetchall()
        
        if unlinked_users:
            for user in unlinked_users:
                print(f"   ID: {user[0]}, Логин: {user[1]}, Роль: {user[2]}")
        else:
            print("   ✅ Все пользователи имеют корректные связи")
        
        # 3. Проверяем клиентов без пользователей
        print("\n👤 Клиенты без пользователей:")
        print("-" * 80)
        
        cur.execute("""
            SELECT c."id_клиента", c."Фамилия", c."Имя"
            FROM public."Клиент" c
            LEFT JOIN public."Пользователи" u ON c."id_клиента" = u."id_клиента"
            WHERE u."id_пользователя" IS NULL;
        """)
        
        orphan_clients = cur.fetchall()
        
        if orphan_clients:
            for client in orphan_clients:
                print(f"   ID: {client[0]}, Имя: {client[2]} {client[1]}")
        else:
            print("   ✅ Все клиенты связаны с пользователями")
        
        # 4. Проверяем подрядчиков без пользователей
        print("\n👷 Подрядчики без пользователей:")
        print("-" * 80)
        
        cur.execute("""
            SELECT p."id_подрядчика", p."Наименование_организации"
            FROM public."Подрядчик" p
            LEFT JOIN public."Пользователи" u ON p."id_подрядчика" = u."id_подрядчика"
            WHERE u."id_пользователя" IS NULL;
        """)
        
        orphan_contractors = cur.fetchall()
        
        if orphan_contractors:
            for contractor in orphan_contractors:
                print(f"   ID: {contractor[0]}, Организация: {contractor[1]}")
        else:
            print("   ✅ Все подрядчики связаны с пользователями")
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")

def fix_orphan_records():
    """Исправление записей без связей"""
    
    print("\n🔧 Исправление записей без связей")
    print("=" * 70)
    
    try:
        conn = psycopg2.connect(**Config.get_db_config())
        cur = conn.cursor()
        
        # 1. Находим пользователей-клиентов без id_клиента
        cur.execute("""
            SELECT "id_пользователя", "логин"
            FROM public."Пользователи"
            WHERE "роль" = 'клиент' AND "id_клиента" IS NULL;
        """)
        
        client_users = cur.fetchall()
        
        if client_users:
            print(f"👤 Найдено {len(client_users)} клиентов без профиля:")
            for user in client_users:
                user_id, login = user
                print(f"   Создаем профиль для клиента: {login} (ID: {user_id})")
                
                # Создаем профиль клиента
                client_query = '''
                    INSERT INTO public."Клиент" 
                    ("Фамилия", "Имя", "Отчество", "Серия_паспорта", "Номер_паспорта", 
                     "Номер_телефона", "Бюджет") 
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING "id_клиента"
                '''
                
                client_params = (
                    'Неизвестно',  # Фамилия
                    login,         # Имя
                    '',            # Отчество
                    '0000',        # Серия паспорта
                    '000000',      # Номер паспорта
                    '',            # Телефон
                    0.0            # Бюджет
                )
                
                cur.execute(client_query, client_params)
                new_client_id = cur.fetchone()[0] if cur.rowcount > 0 else None
                
                if new_client_id:
                    # Обновляем пользователя
                    update_query = '''
                        UPDATE public."Пользователи"
                        SET "id_клиента" = %s
                        WHERE "id_пользователя" = %s
                    '''
                    cur.execute(update_query, (new_client_id, user_id))
                    print(f"     ✅ Профиль создан с ID: {new_client_id}")
        
        # 2. Находим пользователей-подрядчиков без id_подрядчика
        cur.execute("""
            SELECT "id_пользователя", "логин"
            FROM public."Пользователи"
            WHERE "роль" = 'подрядчик' AND "id_подрядчика" IS NULL;
        """)
        
        contractor_users = cur.fetchall()
        
        if contractor_users:
            print(f"\n👷 Найдено {len(contractor_users)} подрядчиков без профиля:")
            for user in contractor_users:
                user_id, login = user
                print(f"   Создаем профиль для подрядчика: {login} (ID: {user_id})")
                
                # Создаем профиль подрядчика
                contractor_query = '''
                    INSERT INTO public."Подрядчик" 
                    ("Наименование_организации", "Специализация", 
                     "Стоимость_услуг", "Доступность") 
                    VALUES (%s, %s, %s, %s)
                    RETURNING "id_подрядчика"
                '''
                
                contractor_params = (
                    f'Организация {login}',  # Название организации
                    'Общие работы',           # Специализация
                    1000.0,                   # Стоимость услуг
                    True                      # Доступность
                )
                
                cur.execute(contractor_query, contractor_params)
                new_contractor_id = cur.fetchone()[0] if cur.rowcount > 0 else None
                
                if new_contractor_id:
                    # Обновляем пользователя
                    update_query = '''
                        UPDATE public."Пользователи"
                        SET "id_подрядчика" = %s
                        WHERE "id_пользователя" = %s
                    '''
                    cur.execute(update_query, (new_contractor_id, user_id))
                    print(f"     ✅ Профиль создан с ID: {new_contractor_id}")
        
        conn.commit()
        print("\n✅ Исправление завершено!")
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Ошибка при исправлении: {e}")
        if conn:
            conn.rollback()

if __name__ == "__main__":
    print("=" * 70)
    print("🔄 ПРОВЕРКА И ИСПРАВЛЕНИЕ СВЯЗЕЙ ПОЛЬЗОВАТЕЛЕЙ")
    print("=" * 70)
    
    check_user_links()
    
    # Спросить пользователя, хочет ли он исправить записи
    response = input("\n🔧 Исправить записи без связей? (y/n): ")
    if response.lower() == 'y':
        fix_orphan_records()
        print("\n" + "=" * 70)
        print("🔄 Проверяем после исправления...")
        print("=" * 70)
        check_user_links()
    
    print("\n" + "=" * 70)
    print("🎯 РЕКОМЕНДАЦИИ:")
    print("1. Зарегистрируйте нового клиента")
    print("2. Проверьте, что создалась запись в таблице Клиент")
    print("3. Проверьте, что пользователь получил id_клиента")
    print("4. Повторите для подрядчика")
    print("=" * 70)