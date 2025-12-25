import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Конфигурация Flask приложения"""
    # Безопасность
    SECRET_KEY = os.getenv('SECRET_KEY', 'repair-service-secret-key-2025-tusur')
    
    # Настройки приложения
    APP_NAME = "Онлайн-сервис ремонтных услуг"
    APP_UNIVERSITY = "ТУСУР"
    APP_VERSION = "2.0.0"
    
    # Настройки базы данных
    @staticmethod
    def get_db_config():
        return {
            'dbname': os.getenv('DB_NAME', 'Kursach'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', 'password'),
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': os.getenv('DB_PORT', '5432')
        }
    
    # Настройки сессии
    SESSION_TYPE = 'filesystem'
    SESSION_PERMANENT = False
    PERMANENT_SESSION_LIFETIME = 3600  # 1 час