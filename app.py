from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
import psycopg2
from psycopg2 import Error
from config import Config
import json
from datetime import datetime, timedelta
import hashlib
from functools import wraps

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

# ========== ДЕКОРАТОРЫ ДЛЯ ПРОВЕРКИ ДОСТУПА ==========

def login_required(f):
    """Декоратор для проверки авторизации"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Требуется авторизация', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Декоратор для проверки прав администратора"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Требуется авторизация', 'warning')
            return redirect(url_for('login'))
        if session.get('role') != 'администратор':
            flash('Доступ запрещен. Требуются права администратора', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def client_required(f):
    """Декоратор для проверки прав клиента"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Требуется авторизация', 'warning')
            return redirect(url_for('login'))
        if session.get('role') != 'клиент':
            flash('Доступ запрещен. Требуются права клиента', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def contractor_required(f):
    """Декоратор для проверки прав подрядчика"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Требуется авторизация', 'warning')
            return redirect(url_for('login'))
        if session.get('role') != 'подрядчик':
            flash('Доступ запрещен. Требуются права подрядчика', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

def get_db_connection():
    """Создает соединение с базой данных"""
    config = Config.get_db_config()
    return psycopg2.connect(**config)

def execute_query(query, params=None, fetch=False, commit=False):
    """Универсальная функция для выполнения SQL запросов"""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        if params:
            cur.execute(query, params)
        else:
            cur.execute(query)
        
        result = None
        if fetch:
            result = cur.fetchall()
        
        if commit:
            conn.commit()
        
        cur.close()
        return result
        
    except Error as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def hash_password(password):
    """Хеширование пароля с помощью SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def check_password(stored_hash, password):
    """Проверка пароля"""
    return stored_hash == hash_password(password)

# ========== АВТОРИЗАЦИЯ И РЕГИСТРАЦИЯ ==========

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Страница входа в систему по номеру телефона"""
    if request.method == 'POST':
        phone = request.form.get('phone')
        password = request.form.get('password')
        
        print(f"🔐 Попытка входа: телефон='{phone}'")
        
        try:
            # Проверяем пользователя в базе
            query = '''
                SELECT "id_пользователя", "номер_телефона", "пароль", "роль", 
                       "id_клиента", "id_подрядчика", "email", "активен"
                FROM public."Пользователи" 
                WHERE "номер_телефона" = %s
            '''
            user = execute_query(query, (phone,), fetch=True)
            
            if user:
                if not user[0][7]:  # Проверяем активен ли пользователь
                    flash('Пользователь заблокирован', 'danger')
                elif check_password(user[0][2], password):
                    # Сохраняем данные в сессии
                    session['user_id'] = user[0][0]
                    session['phone'] = user[0][1]
                    session['role'] = user[0][3]
                    session['client_id'] = user[0][4]
                    session['contractor_id'] = user[0][5]
                    session['email'] = user[0][6]
                    
                    flash(f'Добро пожаловать!', 'success')
                    
                    # Перенаправляем в зависимости от роли
                    if user[0][3] == 'администратор':
                        return redirect(url_for('admin_dashboard'))
                    elif user[0][3] == 'подрядчик':
                        return redirect(url_for('contractor_dashboard'))
                    else:
                        return redirect(url_for('client_dashboard'))
                else:
                    flash('Неверный пароль', 'danger')
            else:
                flash('Пользователь не найден', 'danger')
                
        except Exception as e:
            flash(f'Ошибка при авторизации: {str(e)}', 'danger')
    
    # Если пользователь уже авторизован, перенаправляем
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    return render_template('auth/login.html', title="Вход в систему")

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Регистрация нового пользователя по номеру телефона"""
    if request.method == 'POST':
        try:
            phone = request.form.get('phone')
            password = request.form.get('password')
            confirm_password = request.form.get('confirm_password')
            email = request.form.get('email', '').strip()
            role = request.form.get('role')
            
            print(f"🔐 Регистрация: телефон='{phone}', роль='{role}'")
            
            # Проверка паролей
            if password != confirm_password:
                flash('Пароли не совпадают', 'danger')
                return render_template('auth/register.html')
            
            if len(password) < 6:
                flash('Пароль должен содержать минимум 6 символов', 'danger')
                return render_template('auth/register.html')
            
            # Проверяем номер телефона
            if not phone or len(phone) < 10:
                flash('Введите корректный номер телефона', 'danger')
                return render_template('auth/register.html')
            
            # Проверяем, не занят ли номер телефона
            check_query = 'SELECT "id_пользователя" FROM public."Пользователи" WHERE "номер_телефона" = %s'
            existing = execute_query(check_query, (phone,), fetch=True)
            
            if existing:
                flash('Пользователь с таким номером телефона уже существует', 'danger')
                return render_template('auth/register.html')
            
            # Хешируем пароль
            hashed_password = hash_password(password)
            
            # В зависимости от роли создаем соответствующую запись
            client_id = None
            contractor_id = None
            
            if role == 'клиент':
                # Получаем данные клиента из формы
                last_name = request.form.get('last_name', '').strip()
                first_name = request.form.get('first_name', '').strip()
                middle_name = request.form.get('middle_name', '').strip()
                passport_series = request.form.get('passport_series', '').strip()
                passport_number = request.form.get('passport_number', '').strip()
                budget_str = request.form.get('budget', '0').strip()
                
                # Парсим бюджет
                try:
                    budget = float(budget_str) if budget_str else 0.0
                except ValueError:
                    budget = 0.0
                
                print(f"👤 Данные клиента: {last_name} {first_name}, тел: {phone}, бюджет: {budget}")
                
                # Проверяем обязательные поля для клиента
                if not last_name or not first_name:
                    flash('Для регистрации клиента заполните фамилию и имя', 'warning')
                    return render_template('auth/register.html')
                
                # Создаем запись клиента
                client_query = '''
                    INSERT INTO public."Клиент" 
                    ("Фамилия", "Имя", "Отчество", "Серия_паспорта", "Номер_паспорта", 
                     "Номер_телефона", "Бюджет") 
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING "id_клиента"
                '''
                
                client_params = (
                    last_name,
                    first_name,
                    middle_name if middle_name else None,
                    passport_series if passport_series else '0000',
                    passport_number if passport_number else '000000',
                    phone,
                    budget
                )
                
                try:
                    client_result = execute_query(client_query, client_params, fetch=True, commit=True)
                    client_id = client_result[0][0] if client_result else None
                    print(f"✅ Клиент создан с ID: {client_id}")
                except Exception as e:
                    print(f"❌ Ошибка создания клиента: {e}")
                    flash(f'Ошибка при создании профиля клиента: {str(e)}', 'danger')
                    return render_template('auth/register.html')
                
            elif role == 'подрядчик':
                # Получаем данные подрядчика из формы
                company_name = request.form.get('company_name', '').strip()
                specialization = request.form.get('specialization', '').strip()
                price_str = request.form.get('price', '1000').strip()
                
                # Парсим стоимость услуг
                try:
                    price = float(price_str) if price_str else 1000.0
                except ValueError:
                    price = 1000.0
                
                print(f"👷 Данные подрядчика: {company_name}, спец: {specialization}, цена: {price}")
                
                # Проверяем обязательные поля для подрядчика
                if not company_name:
                    flash('Для регистрации подрядчика заполните название организации', 'warning')
                    return render_template('auth/register.html')
                
                # Создаем запись подрядчика
                contractor_query = '''
                    INSERT INTO public."Подрядчик" 
                    ("Наименование_организации", "Специализация", 
                     "Стоимость_услуг", "Доступность") 
                    VALUES (%s, %s, %s, %s)
                    RETURNING "id_подрядчика"
                '''
                
                contractor_params = (
                    company_name,
                    specialization,
                    price,
                    True  # По умолчанию доступен
                )
                
                try:
                    contractor_result = execute_query(contractor_query, contractor_params, fetch=True, commit=True)
                    contractor_id = contractor_result[0][0] if contractor_result else None
                    print(f"✅ Подрядчик создан с ID: {contractor_id}")
                    
                except Exception as e:
                    print(f"❌ Ошибка создания подрядчика: {e}")
                    flash(f'Ошибка при создании профиля подрядчика: {str(e)}', 'danger')
                    return render_template('auth/register.html')
            
            # Создаем пользователя с привязкой к клиенту/подрядчику
            user_query = '''
                INSERT INTO public."Пользователи" 
                ("email", "пароль", "номер_телефона", "роль", 
                 "id_клиента", "id_подрядчика") 
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING "id_пользователя"
            '''
            user_params = (email if email else None, hashed_password, phone, role, client_id, contractor_id)
            
            try:
                user_result = execute_query(user_query, user_params, fetch=True, commit=True)
                user_id = user_result[0][0] if user_result else None
                print(f"✅ Пользователь создан с ID: {user_id}")
                
            except Exception as e:
                print(f"❌ Ошибка создания пользователя: {e}")
                flash(f'Ошибка при создании пользователя: {str(e)}', 'danger')
                return render_template('auth/register.html')
            
            # Если регистрация успешна, сразу логиним пользователя
            if user_id:
                # Сохраняем данные в сессии
                session['user_id'] = user_id
                session['phone'] = phone
                session['role'] = role
                session['client_id'] = client_id
                session['contractor_id'] = contractor_id
                session['email'] = email if email else ''
                
                flash('Регистрация успешна!', 'success')
                
                # Перенаправляем в зависимости от роли
                if role == 'администратор':
                    return redirect(url_for('admin_dashboard'))
                elif role == 'подрядчик':
                    return redirect(url_for('contractor_dashboard'))
                else:
                    return redirect(url_for('client_dashboard'))
            
        except Exception as e:
            flash(f'Ошибка при регистрации: {str(e)}', 'danger')
            print(f"🔥 Критическая ошибка регистрации: {e}")
    
    return render_template('auth/register.html', title="Регистрация")

@app.route('/logout')
def logout():
    """Выход из системы"""
    session.clear()
    flash('Вы успешно вышли из системы', 'info')
    return redirect(url_for('index'))

# ========== ПУБЛИЧНЫЕ СТРАНИЦЫ ==========

@app.route('/')
def index():
    """Публичная главная страница"""
    try:
        # Получаем публичную статистику
        stats = {}
        stats['available_contractors'] = execute_query(
            'SELECT COUNT(*) FROM public."Подрядчик" WHERE "Доступность" = true;',
            fetch=True
        )[0][0]
        
        return render_template('public/index.html', 
                             stats=stats,
                             app_name=Config.APP_NAME)
                             
    except Exception as e:
        return render_template('public/index.html', 
                             stats={},
                             app_name=Config.APP_NAME)

@app.route('/about')
def about():
    """Страница 'О нас'"""
    return render_template('public/about.html', title="О нас")

@app.route('/contact')
def contact():
    """Страница 'Контакты'"""
    return render_template('public/contact.html', title="Контакты")

# ========== ОБЩАЯ ПАНЕЛЬ ==========

@app.route('/dashboard')
@login_required
def dashboard():
    """Общая панель в зависимости от роли"""
    if session.get('role') == 'администратор':
        return redirect(url_for('admin_dashboard'))
    elif session.get('role') == 'подрядчик':
        return redirect(url_for('contractor_dashboard'))
    else:
        return redirect(url_for('client_dashboard'))

# ========== ЛИЧНЫЙ КАБИНЕТ КЛИЕНТА ==========

@app.route('/client')
@client_required
def client_dashboard():
    """Панель клиента"""
    try:
        client_id = session.get('client_id')
        
        if not client_id:
            flash('Ошибка: ID клиента не найден в сессии', 'danger')
            return redirect(url_for('login'))
        
        # Получаем данные клиента
        client_query = 'SELECT * FROM public."Клиент" WHERE "id_клиента" = %s;'
        client_data = execute_query(client_query, (client_id,), fetch=True)
        
        if not client_data:
            flash('Данные клиента не найдены', 'danger')
            return render_template('client/dashboard.html',
                                 client=None,
                                 requests=[],
                                 contracts=[],
                                 contractors=[],
                                 title="Личный кабинет клиента")
        
        # Получаем запросы клиента
        requests_query = '''
            SELECT * FROM public."Запрос" 
            WHERE "id_клиента" = %s 
            ORDER BY "id_запроса" DESC;
        '''
        requests_data = execute_query(requests_query, (client_id,), fetch=True)
        
        # Получаем договоры клиента
        contracts_query = '''
            SELECT d."id_договора", d."id_подрядчика", d."id_запроса", d."id_клиента",
                d."Стоимость_работ", d."Дата_подписания", d."Дата_окончания_работ",
                p."Наименование_организации" as "Подрядчик"
            FROM public."Договор" d
            LEFT JOIN public."Подрядчик" p ON d."id_подрядчика" = p."id_подрядчика"
            WHERE d."id_клиента" = %s
            ORDER BY d."id_договора" DESC;
        '''
        contracts_data = execute_query(contracts_query, (client_id,), fetch=True)
        
        # Получаем доступных подрядчиков
        contractors_query = '''
            SELECT * FROM public."Подрядчик" 
            WHERE "Доступность" = true
            ORDER BY "Стоимость_услуг";
        '''
        contractors_data = execute_query(contractors_query, fetch=True)
        
        return render_template('client/dashboard.html',
                             client=client_data[0],
                             requests=requests_data,
                             contracts=contracts_data,
                             contractors=contractors_data,
                             title="Личный кабинет клиента")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке данных: {str(e)}', 'danger')
        print(f"Ошибка в client_dashboard: {e}")
        return render_template('client/dashboard.html',
                             client=None,
                             requests=[],
                             contracts=[],
                             contractors=[],
                             title="Личный кабинет клиента")

@app.route('/client/profile', methods=['GET', 'POST'])
@client_required
def client_profile():
    """Редактирование профиля клиента"""
    client_id = session.get('client_id')
    
    if not client_id:
        flash('Сессия устарела. Пожалуйста, войдите снова', 'danger')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            # Получаем данные из формы
            last_name = request.form.get('last_name', '').strip()
            first_name = request.form.get('first_name', '').strip()
            middle_name = request.form.get('middle_name', '').strip()
            passport_series = request.form.get('passport_series', '').strip()
            passport_number = request.form.get('passport_number', '').strip()
            phone = request.form.get('phone', '').strip()
            budget_str = request.form.get('budget', '0').strip()
            email = request.form.get('email', '').strip()
            
            # Парсим бюджет
            try:
                budget = float(budget_str) if budget_str else 0.0
            except ValueError:
                budget = 0.0
            
            # Обновляем данные клиента
            update_client_query = '''
                UPDATE public."Клиент" 
                SET "Фамилия" = %s, "Имя" = %s, "Отчество" = %s,
                    "Серия_паспорта" = %s, "Номер_паспорта" = %s,
                    "Номер_телефона" = %s, "Бюджет" = %s
                WHERE "id_клиента" = %s
            '''
            
            client_params = (
                last_name,
                first_name,
                middle_name if middle_name else None,
                passport_series,
                passport_number,
                phone,
                budget,
                client_id
            )
            
            execute_query(update_client_query, client_params, commit=True)
            
            # Обновляем телефон в сессии
            session['phone'] = phone
            
            # Обновляем email пользователя (если изменился)
            if email:
                update_user_query = '''
                    UPDATE public."Пользователи" 
                    SET "email" = %s
                    WHERE "id_клиента" = %s
                '''
                execute_query(update_user_query, (email, client_id), commit=True)
                session['email'] = email
            
            flash('Профиль успешно обновлен!', 'success')
            return redirect(url_for('client_dashboard'))
            
        except Exception as e:
            flash(f'Ошибка при обновлении профиля: {str(e)}', 'danger')
    
    # GET запрос - показываем текущие данные
    try:
        # Получаем данные клиента
        client_query = 'SELECT * FROM public."Клиент" WHERE "id_клиента" = %s;'
        client_data = execute_query(client_query, (client_id,), fetch=True)
        
        if not client_data:
            flash('Данные клиента не найдены', 'danger')
            return redirect(url_for('client_dashboard'))
        
        # Получаем email пользователя
        user_query = 'SELECT "email" FROM public."Пользователи" WHERE "id_клиента" = %s;'
        user_data = execute_query(user_query, (client_id,), fetch=True)
        
        client = client_data[0]
        email = user_data[0][0] if user_data and user_data[0] else ''
        
        return render_template('client/profile.html',
                             client=client,
                             email=email,
                             title="Редактирование профиля")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке данных: {str(e)}', 'danger')
        return redirect(url_for('client_dashboard'))

@app.route('/client/new_request', methods=['GET', 'POST'])
@client_required
def client_new_request():
    """Создание нового запроса клиентом"""
    if request.method == 'POST':
        try:
            client_id = session.get('client_id')
            
            if not client_id:
                flash('Сессия устарела. Пожалуйста, войдите снова', 'danger')
                return redirect(url_for('login'))
            
            # Получаем данные из формы
            repair_type = request.form.get('тип_ремонта', 'Косметический')
            address = request.form.get('адрес', '')
            area_str = request.form.get('площадь', '0')
            
            # Проверяем обязательные поля
            if not address:
                flash('Укажите адрес объекта', 'danger')
                return render_template('client/new_request.html')
            
            try:
                area = float(area_str)
                if area <= 0:
                    flash('Площадь должна быть больше 0', 'danger')
                    return render_template('client/new_request.html')
            except ValueError:
                flash('Укажите корректную площадь', 'danger')
                return render_template('client/new_request.html')
            
            query = """
                INSERT INTO public."Запрос" 
                ("id_клиента", "Статус_запроса", "Тип_ремонта", 
                 "Адрес", "Площадь_объекта") 
                VALUES (%s, %s, %s, %s, %s)
                RETURNING "id_запроса";
            """
            
            params = (
                client_id,
                'В процессе',
                repair_type,
                address,
                area
            )
            
            result = execute_query(query, params, fetch=True, commit=True)
            request_id = result[0][0] if result else None
            
            flash(f'Запрос успешно создан! Номер запроса: {request_id}', 'success')
            return redirect(url_for('client_dashboard'))
            
        except Exception as e:
            flash(f'Ошибка при создании запроса: {str(e)}', 'danger')
            print(f"Ошибка создания запроса: {e}")
    
    return render_template('client/new_request.html', title="Новый запрос на ремонт")

# ========== ЛИЧНЫЙ КАБИНЕТ ПОДРЯДЧИКА ==========

@app.route('/contractor')
@contractor_required
def contractor_dashboard():
    """Панель подрядчика"""
    try:
        contractor_id = session.get('contractor_id')
        
        if not contractor_id:
            flash('Ошибка: ID подрядчика не найден в сессии', 'danger')
            return redirect(url_for('login'))
        
        # Получаем данные подрядчика
        contractor_query = 'SELECT * FROM public."Подрядчик" WHERE "id_подрядчика" = %s;'
        contractor_data = execute_query(contractor_query, (contractor_id,), fetch=True)
        
        # Если подрядчик не найден, перенаправляем на заполнение профиля
        if not contractor_data:
            flash('Профиль подрядчика не найден. Заполните данные профиля.', 'warning')
            return redirect(url_for('contractor_profile'))
        
        contractor = contractor_data[0]
        
        # Проверяем, есть ли активные договоры
        today = datetime.now().date()
        active_contracts_query = '''
            SELECT COUNT(*) FROM public."Договор" 
            WHERE "id_подрядчика" = %s AND "Дата_окончания_работ" >= %s
        '''
        active_count_result = execute_query(active_contracts_query, (contractor_id, today), fetch=True)
        active_contracts_count = active_count_result[0][0] if active_count_result and active_count_result[0][0] else 0
        
        # Если есть активные договоры, принудительно делаем недоступным
        if active_contracts_count > 0 and contractor[4]:  # contractor[4] - доступность
            # Обновляем в БД
            update_query = 'UPDATE public."Подрядчик" SET "Доступность" = false WHERE "id_подрядчика" = %s'
            execute_query(update_query, (contractor_id,), commit=True)
            # Обновляем локальные данные
            contractor = (contractor[0], contractor[1], contractor[2], contractor[3], False)
        
        # Получаем активные запросы (в процессе)
        active_requests_query = '''
            SELECT z.*, k."Фамилия" || ' ' || LEFT(k."Имя", 1) || '.' as "Клиент"
            FROM public."Запрос" z
            LEFT JOIN public."Клиент" k ON z."id_клиента" = k."id_клиента"
            WHERE z."Статус_запроса" = 'В процессе'
            ORDER BY z."id_запроса" DESC;
        '''
        active_requests = execute_query(active_requests_query, fetch=True)
        
        # Получаем договоры подрядчика
        contracts_query = '''
            SELECT d."id_договора", d."id_подрядчика", d."id_запроса", d."id_клиента",
                d."Стоимость_работ", d."Дата_подписания", d."Дата_окончания_работ",
                k."Фамилия" || ' ' || k."Имя" as "Клиент",
                z."Тип_ремонта", z."Адрес"
            FROM public."Договор" d
            LEFT JOIN public."Клиент" k ON d."id_клиента" = k."id_клиента"
            LEFT JOIN public."Запрос" z ON d."id_запроса" = z."id_запроса"
            WHERE d."id_подрядчика" = %s
            ORDER BY d."Дата_окончания_работ" DESC;
        '''
        contracts_data = execute_query(contracts_query, (contractor_id,), fetch=True)
        
        # Вычисляем дату через 30 дней для формы
        thirty_days_later = today + timedelta(days=30)
        
        return render_template('contractor/dashboard.html',
                             contractor=contractor,
                             active_requests=active_requests,
                             contracts=contracts_data,
                             active_contracts_count=active_contracts_count,
                             today=today,
                             thirty_days_later=thirty_days_later,
                             title="Личный кабинет подрядчика")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке данных: {str(e)}', 'danger')
        print(f"Ошибка в contractor_dashboard: {e}")
        return render_template('contractor/dashboard.html',
                             contractor=None,
                             active_requests=[],
                             contracts=[],
                             active_contracts_count=0,
                             today=datetime.now().date(),
                             thirty_days_later=(datetime.now().date() + timedelta(days=30)),
                             title="Личный кабинет подрядчика")

@app.route('/contractor/profile', methods=['GET', 'POST'])
@contractor_required
def contractor_profile():
    """Редактирование профиля подрядчика"""
    contractor_id = session.get('contractor_id')
    
    if not contractor_id:
        flash('Сессия устарела. Пожалуйста, войдите снова', 'danger')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            # Получаем данные из формы
            company_name = request.form.get('company_name', '').strip()
            specialization = request.form.get('specialization', '').strip()
            price_str = request.form.get('price', '0').strip()
            available = request.form.get('available') == 'true'
            email = request.form.get('email', '').strip()
            
            # Парсим стоимость услуг
            try:
                price = float(price_str) if price_str else 0.0
            except ValueError:
                price = 0.0
            
            # Проверяем, есть ли активные договоры
            today = datetime.now().date()
            active_contracts_query = '''
                SELECT COUNT(*) FROM public."Договор" 
                WHERE "id_подрядчика" = %s AND "Дата_окончания_работ" >= %s
            '''
            active_count = execute_query(active_contracts_query, (contractor_id, today), fetch=True)
            
            # Если есть активные договоры, принудительно делаем недоступным
            if active_count and active_count[0][0] > 0:
                if available:
                    flash('Есть активные договоры. Вы будете отмечены как "Не доступен"', 'warning')
                available = False
            
            # Проверяем, существует ли уже запись подрядчика
            check_query = 'SELECT COUNT(*) FROM public."Подрядчик" WHERE "id_подрядчика" = %s;'
            exists = execute_query(check_query, (contractor_id,), fetch=True)[0][0]
            
            if exists > 0:
                # Обновляем данные подрядчика
                update_contractor_query = '''
                    UPDATE public."Подрядчик" 
                    SET "Наименование_организации" = %s, 
                        "Специализация" = %s,
                        "Стоимость_услуг" = %s,
                        "Доступность" = %s
                    WHERE "id_подрядчика" = %s
                '''
                
                contractor_params = (
                    company_name,
                    specialization,
                    price,
                    available,
                    contractor_id
                )
                
                execute_query(update_contractor_query, contractor_params, commit=True)
            else:
                # Создаем новую запись подрядчика
                insert_contractor_query = '''
                    INSERT INTO public."Подрядчик" 
                    ("id_подрядчика", "Наименование_организации", "Специализация", 
                     "Стоимость_услуг", "Доступность") 
                    VALUES (%s, %s, %s, %s, %s)
                '''
                
                contractor_params = (
                    contractor_id,
                    company_name,
                    specialization,
                    price,
                    available
                )
                
                execute_query(insert_contractor_query, contractor_params, commit=True)
            
            # Обновляем email пользователя (если изменился)
            if email:
                update_user_query = '''
                    UPDATE public."Пользователи" 
                    SET "email" = %s
                    WHERE "id_подрядчика" = %s
                '''
                execute_query(update_user_query, (email, contractor_id), commit=True)
                session['email'] = email
            
            flash('Профиль успешно обновлен!', 'success')
            return redirect(url_for('contractor_dashboard'))
            
        except Exception as e:
            flash(f'Ошибка при обновлении профиля: {str(e)}', 'danger')
            print(f"Ошибка обновления профиля подрядчика: {e}")
    
    # GET запрос - показываем текущие данные
    try:
        # Получаем данные подрядчика
        contractor_query = 'SELECT * FROM public."Подрядчик" WHERE "id_подрядчика" = %s;'
        contractor_data = execute_query(contractor_query, (contractor_id,), fetch=True)
        
        # Проверяем активные договоры
        today = datetime.now().date()
        active_contracts_query = '''
            SELECT COUNT(*) FROM public."Договор" 
            WHERE "id_подрядчика" = %s AND "Дата_окончания_работ" >= %s
        '''
        active_count = execute_query(active_contracts_query, (contractor_id, today), fetch=True)
        
        # Если есть активные договоры, принудительно делаем недоступным в БД
        if active_count and active_count[0][0] > 0 and contractor_data and contractor_data[0][4]:
            # Обновляем в БД
            update_query = 'UPDATE public."Подрядчик" SET "Доступность" = false WHERE "id_подрядчика" = %s'
            execute_query(update_query, (contractor_id,), commit=True)
            # Обновляем локальные данные
            contractor_data = ((contractor_data[0][0], contractor_data[0][1], contractor_data[0][2], 
                              contractor_data[0][3], False),)
        
        # Получаем email пользователя
        user_query = 'SELECT "email" FROM public."Пользователи" WHERE "id_подрядчика" = %s;'
        user_data = execute_query(user_query, (contractor_id,), fetch=True)
        
        contractor = contractor_data[0] if contractor_data else None
        email = user_data[0][0] if user_data and user_data[0] else ''
        
        return render_template('contractor/profile.html',
                             contractor=contractor,
                             email=email,
                             title="Редактирование профиля")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке данных: {str(e)}', 'danger')
        print(f"Ошибка загрузки профиля подрядчика: {e}")
        return redirect(url_for('contractor_dashboard'))

@app.route('/contractor/accept_request/<int:request_id>', methods=['POST'])
@contractor_required
def contractor_accept_request(request_id):
    """Принятие запроса подрядчиком"""
    try:
        contractor_id = session.get('contractor_id')
        
        if not contractor_id:
            flash('Сессия устарела. Пожалуйста, войдите снова', 'danger')
            return redirect(url_for('login'))
        
        # Получаем данные запроса
        request_query = 'SELECT * FROM public."Запрос" WHERE "id_запроса" = %s;'
        request_data = execute_query(request_query, (request_id,), fetch=True)
        
        if not request_data:
            flash('Запрос не найден', 'danger')
            return redirect(url_for('contractor_dashboard'))
        
        # Получаем данные подрядчика
        contractor_query = 'SELECT "Стоимость_услуг" FROM public."Подрядчик" WHERE "id_подрядчика" = %s;'
        contractor_price = execute_query(contractor_query, (contractor_id,), fetch=True)[0][0]
        
        # Рассчитываем стоимость
        area = request_data[0][5]  # Площадь объекта (индекс 5)
        total_cost = area * contractor_price
        
        # Получаем дату окончания
        end_date_str = request.form.get('end_date')
        if end_date_str:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        else:
            # Правильное сложение даты и timedelta
            end_date = datetime.now().date() + timedelta(days=30)
        
        # Создаем договор
        contract_query = """
            INSERT INTO public."Договор" 
            ("id_подрядчика", "id_запроса", "id_клиента",
             "Стоимость_работ", "Дата_подписания", "Дата_окончания_работ") 
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING "id_договора";
        """
        
        contract_params = (
            contractor_id,
            request_id,
            request_data[0][1],  # ID клиента (индекс 1)
            total_cost,
            datetime.now().date(),
            end_date
        )
        
        result = execute_query(contract_query, contract_params, fetch=True, commit=True)
        contract_id = result[0][0] if result else None
        
        # Обновляем статус запроса
        update_request_query = """
            UPDATE public."Запрос" 
            SET "Статус_запроса" = 'Завершен' 
            WHERE "id_запроса" = %s;
        """
        execute_query(update_request_query, (request_id,), commit=True)
        
        # Помечаем подрядчика как занятого до даты окончания работ
        update_contractor_query = """
            UPDATE public."Подрядчик" 
            SET "Доступность" = false 
            WHERE "id_подрядчика" = %s;
        """
        execute_query(update_contractor_query, (contractor_id,), commit=True)
        
        flash(f'Запрос принят! Создан договор №{contract_id}. Стоимость: {total_cost:.2f} руб.', 'success')
        
    except Exception as e:
        flash(f'Ошибка при принятии запроса: {str(e)}', 'danger')
        print(f"🔥 Ошибка в contractor_accept_request: {e}")
    
    return redirect(url_for('contractor_dashboard'))

@app.route('/contractor/update_availability', methods=['POST'])
@contractor_required
def contractor_update_availability():
    """Обновление доступности подрядчика"""
    try:
        contractor_id = session.get('contractor_id')
        
        if not contractor_id:
            flash('Сессия устарела. Пожалуйста, войдите снова', 'danger')
            return redirect(url_for('login'))
        
        # Получаем текущее состояние из формы
        available = request.form.get('available') == 'true'
        
        print(f"🔄 Запрос на изменение доступности: contractor_id={contractor_id}, available={available}")
        
        # Проверяем, есть ли активные договоры
        today = datetime.now().date()
        active_contracts_query = '''
            SELECT COUNT(*) FROM public."Договор" 
            WHERE "id_подрядчика" = %s 
            AND "Дата_окончания_работ" >= %s
        '''
        active_count_result = execute_query(active_contracts_query, (contractor_id, today), fetch=True)
        
        active_contracts_count = 0
        if active_count_result and active_count_result[0][0]:
            active_contracts_count = active_count_result[0][0]
        
        # Если пытаемся стать доступным, но есть активные договоры
        if available and active_contracts_count > 0:
            flash(f'Нельзя стать доступным: у вас {active_contracts_count} активных договоров. Завершите их сначала.', 'warning')
            # Принудительно устанавливаем недоступность
            available = False
        
        # Обновляем доступность в БД
        update_query = """
            UPDATE public."Подрядчик" 
            SET "Доступность" = %s 
            WHERE "id_подрядчика" = %s
        """
        
        execute_query(update_query, (available, contractor_id), commit=True)
        
        status_text = "доступен" if available else "занят"
        flash(f'Статус обновлен: теперь вы {status_text} для новых заказов', 'success')
        print(f"✅ Статус подрядчика {contractor_id} изменен на: {available}")
        
        # ПЕРЕЗАГРУЖАЕМ СТРАНИЦУ - это ключевое!
        return redirect(url_for('contractor_dashboard'))
        
    except Exception as e:
        flash(f'Ошибка при обновлении статуса: {str(e)}', 'danger')
        print(f"🔥 Ошибка в contractor_update_availability: {e}")
        return redirect(url_for('contractor_dashboard'))

# ========== ПАНЕЛЬ АДМИНИСТРАТОРА ==========

@app.route('/admin')
@admin_required
def admin_dashboard():
    """Панель администратора"""
    try:
        # Полная статистика
        stats = {}
        
        stats['clients_count'] = execute_query('SELECT COUNT(*) FROM public."Клиент";', fetch=True)[0][0]
        stats['contractors_count'] = execute_query('SELECT COUNT(*) FROM public."Подрядчик";', fetch=True)[0][0]
        stats['requests_count'] = execute_query('SELECT COUNT(*) FROM public."Запрос";', fetch=True)[0][0]
        stats['contracts_count'] = execute_query('SELECT COUNT(*) FROM public."Договор";', fetch=True)[0][0]
        
        stats['active_requests'] = execute_query(
            "SELECT COUNT(*) FROM public.\"Запрос\" WHERE \"Статус_запроса\" = 'В процессе';",
            fetch=True
        )[0][0]
        
        result = execute_query('SELECT SUM("Стоимость_работ") FROM public."Договор";', fetch=True)
        stats['total_contracts_sum'] = float(result[0][0]) if result[0][0] else 0
        
        stats['expired_contracts'] = execute_query(
            "SELECT COUNT(*) FROM public.\"Договор\" WHERE \"Дата_окончания_работ\" < CURRENT_DATE;",
            fetch=True
        )[0][0]
        
        # Пользователи системы - ИСПРАВЛЕННЫЙ ЗАПРОС
        users_query = '''
            SELECT 
                u."id_пользователя",
                u."номер_телефона" as "телефон",
                u."email",
                u."роль",
                u."активен",
                u."дата_регистрации",
                COALESCE(
                    k."Фамилия" || ' ' || k."Имя" || COALESCE(' ' || k."Отчество", ''),
                    p."Наименование_организации", 
                    'Системный администратор'
                ) as "Имя_организация"
            FROM public."Пользователи" u
            LEFT JOIN public."Клиент" k ON u."id_клиента" = k."id_клиента"
            LEFT JOIN public."Подрядчик" p ON u."id_подрядчика" = p."id_подрядчика"
            ORDER BY u."дата_регистрации" DESC;
        '''
        users_data = execute_query(users_query, fetch=True)
        
        return render_template('admin/dashboard.html',
                             stats=stats,
                             users=users_data,
                             title="Панель администратора")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке данных: {str(e)}', 'danger')
        print(f"Ошибка в admin_dashboard: {e}")
        return render_template('admin/dashboard.html',
                             stats={},
                             users=[],
                             title="Панель администратора")

@app.route('/admin/clients')
@admin_required
def admin_clients():
    """Управление клиентами (админ)"""
    try:
        clients_data = execute_query('SELECT * FROM public."Клиент" ORDER BY "id_клиента";', fetch=True)
        
        return render_template('admin/clients.html',
                             clients=clients_data,
                             title="Управление клиентами")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке клиентов: {str(e)}', 'danger')
        return render_template('admin/clients.html',
                             clients=[],
                             title="Управление клиентами")

@app.route('/admin/delete_client/<int:client_id>')
@admin_required
def admin_delete_client(client_id):
    """Удаление клиента администратором"""
    try:
        # Удаляем пользователя, если он есть
        user_query = 'DELETE FROM public."Пользователи" WHERE "id_клиента" = %s;'
        execute_query(user_query, (client_id,), commit=True)
        
        # Удаляем клиента
        client_query = 'DELETE FROM public."Клиент" WHERE "id_клиента" = %s;'
        execute_query(client_query, (client_id,), commit=True)
        
        flash('Клиент успешно удален из системы', 'success')
        
    except Exception as e:
        flash(f'Ошибка при удалении клиента: {str(e)}', 'danger')
    
    return redirect(url_for('admin_clients'))

@app.route('/admin/contractors')
@admin_required
def admin_contractors():
    """Управление подрядчиками (админ)"""
    try:
        contractors_data = execute_query('SELECT * FROM public."Подрядчик" ORDER BY "id_подрядчика";', fetch=True)
        
        return render_template('admin/contractors.html',
                             contractors=contractors_data,
                             title="Управление подрядчиками")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке подрядчиков: {str(e)}', 'danger')
        return render_template('admin/contractors.html',
                             contractors=[],
                             title="Управление подрядчиками")

@app.route('/admin/delete_contractor/<int:contractor_id>')
@admin_required
def admin_delete_contractor(contractor_id):
    """Удаление подрядчика администратором"""
    try:
        # Удаляем пользователя, если он есть
        user_query = 'DELETE FROM public."Пользователи" WHERE "id_подрядчика" = %s;'
        execute_query(user_query, (contractor_id,), commit=True)
        
        # Удаляем подрядчика
        contractor_query = 'DELETE FROM public."Подрядчик" WHERE "id_подрядчика" = %s;'
        execute_query(contractor_query, (contractor_id,), commit=True)
        
        flash('Подрядчик успешно удален из системы', 'success')
        
    except Exception as e:
        flash(f'Ошибка при удалении подрядчика: {str(e)}', 'danger')
    
    return redirect(url_for('admin_contractors'))

@app.route('/admin/users')
@admin_required
def admin_users():
    """Управление пользователями"""
    try:
        # ИСПРАВЛЕННЫЙ ЗАПРОС
        users_query = '''
            SELECT 
                u."id_пользователя",
                u."номер_телефона" as "телефон",
                u."email",
                u."роль",
                u."активен",
                u."дата_регистрации",
                COALESCE(
                    k."Фамилия" || ' ' || k."Имя" || COALESCE(' ' || k."Отчество", ''),
                    p."Наименование_организации", 
                    'Системный администратор'
                ) as "Имя_организация"
            FROM public."Пользователи" u
            LEFT JOIN public."Клиент" k ON u."id_клиента" = k."id_клиента"
            LEFT JOIN public."Подрядчик" p ON u."id_подрядчика" = p."id_подрядчика"
            ORDER BY u."дата_регистрации" DESC;
        '''
        users_data = execute_query(users_query, fetch=True)
        
        return render_template('admin/users.html',
                             users=users_data,
                             title="Управление пользователями")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке пользователей: {str(e)}', 'danger')
        return render_template('admin/users.html',
                             users=[],
                             title="Управление пользователями")

@app.route('/admin/toggle_user/<int:user_id>')
@admin_required
def admin_toggle_user(user_id):
    """Блокировка/разблокировка пользователя"""
    try:
        # Получаем текущий статус
        status_query = 'SELECT "активен", "номер_телефона" FROM public."Пользователи" WHERE "id_пользователя" = %s;'
        result = execute_query(status_query, (user_id,), fetch=True)
        
        if not result:
            flash('Пользователь не найден', 'danger')
            return redirect(url_for('admin_users'))
        
        current_status, phone = result[0]
        
        # Нельзя блокировать администратора
        if phone == '+79999999999':
            flash('Нельзя заблокировать главного администратора', 'warning')
            return redirect(url_for('admin_users'))
        
        # Меняем статус
        new_status = not current_status
        update_query = 'UPDATE public."Пользователи" SET "активен" = %s WHERE "id_пользователя" = %s;'
        execute_query(update_query, (new_status, user_id), commit=True)
        
        status_text = "разблокирован" if new_status else "заблокирован"
        flash(f'Пользователь {phone} {status_text}', 'success')
        
    except Exception as e:
        flash(f'Ошибка при изменении статуса пользователя: {str(e)}', 'danger')
    
    return redirect(url_for('admin_users'))

@app.route('/admin/analytics')
@admin_required
def admin_analytics():
    """Расширенная аналитика для администратора"""
    try:
        # Статистика по месяцам
        monthly_stats = execute_query("""
            SELECT 
                TO_CHAR("Дата_подписания", 'YYYY-MM') as month,
                COUNT(*) as contracts_count,
                SUM("Стоимость_работ") as total_amount
            FROM public."Договор"
            GROUP BY TO_CHAR("Дата_подписания", 'YYYY-MM')
            ORDER BY month DESC
            LIMIT 12;
        """, fetch=True)
        
        # Топ клиентов
        top_clients = execute_query("""
            SELECT 
                k."Фамилия" || ' ' || k."Имя" as client_name,
                COUNT(d."id_договора") as contracts_count,
                SUM(d."Стоимость_работ") as total_amount
            FROM public."Договор" d
            JOIN public."Клиент" k ON d."id_клиента" = k."id_клиента"
            GROUP BY k."id_клиента", k."Фамилия", k."Имя"
            ORDER BY total_amount DESC
            LIMIT 10;
        """, fetch=True)
        
        # Статистика по подрядчикам
        contractor_stats = execute_query("""
            SELECT 
                p."Наименование_организации",
                COUNT(d."id_договора") as contracts_count,
                SUM(d."Стоимость_работ") as total_amount,
                AVG(d."Стоимость_работ") as avg_amount
            FROM public."Договор" d
            JOIN public."Подрядчик" p ON d."id_подрядчика" = p."id_подрядчика"
            GROUP BY p."id_подрядчика", p."Наименование_организации"
            ORDER BY total_amount DESC
            LIMIT 10;
        """, fetch=True)
        
        return render_template('admin/analytics.html',
                             monthly_stats=monthly_stats,
                             top_clients=top_clients,
                             contractor_stats=contractor_stats,
                             title="Аналитика")
                             
    except Exception as e:
        flash(f'Ошибка при загрузке аналитики: {str(e)}', 'danger')
        return render_template('admin/analytics.html',
                             monthly_stats=[],
                             top_clients=[],
                             contractor_stats=[],
                             title="Аналитика")

# ========== ОБРАБОТЧИКИ ОШИБОК ==========

@app.errorhandler(404)
def page_not_found(e):
    return render_template('public/404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('public/500.html'), 500

# ========== ЗАПУСК ПРИЛОЖЕНИЯ ==========

if __name__ == '__main__':
    print("\n" + "="*70)
    print("🚀 ЗАПУСК FLASK ПРИЛОЖЕНИЯ ДЛЯ ОНЛАЙН -СЕРВИСА РЕМОНТНЫХ УСЛУГ")
    print("="*70)
    print(f"Приложение: {Config.APP_NAME}")
    print(f"Версия: {Config.APP_VERSION}")
    print(f"Университет: {Config.APP_UNIVERSITY}")
    print("\n👑 ГОТОВЫЙ АДМИНИСТРАТОР:")
    print("   Телефон: +79999999999")
    print("   Пароль: 123456789")
    print("\n👥 СИСТЕМА РЕГИСТРАЦИИ:")
    print("   • Регистрация по номеру телефона")
    print("   • Раздельные формы для клиентов и подрядчиков")
    print("   • Редактирование профилей в личных кабинетах")
    print("   • Управление доступностью подрядчиков")
    print("="*70)
    print("📡 Сервер запущен по адресу: http://localhost:5000")
    print("🛑 Для остановки нажмите Ctrl+C")
    print("="*70 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)