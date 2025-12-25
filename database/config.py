import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Основные настройки
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-key-change-me'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Название приложения
    APP_NAME = "Онлайн-сервис ремонтных услуг"
    APP_VERSION = "1.0.0"
    APP_AUTHOR = "Попова С.Ю., группа 743-2"
    APP_UNIVERSITY = "ТУСУР"
    
    @staticmethod
    def get_db_config():
        """Получаем конфигурацию для прямого подключения к PostgreSQL"""
        return {
            'host': 'localhost',
            'database': 'Kursach',
            'user': 'postgres',
            'password': os.environ.get('DB_PASSWORD') or 'kursach2025'
        }