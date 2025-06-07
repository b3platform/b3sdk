"""
Базовый класс для интеграционных тестов B3SDK.
Автоматически пропускает тесты если установлена переменная SKIP_INTEGRATION_TESTS.
"""

import os
import unittest
from pathlib import Path
from dotenv import load_dotenv


class BaseIntegrationTest(unittest.TestCase):
    """
    Базовый класс для всех интеграционных тестов.
    
    Автоматически:
    - Загружает переменные окружения из .env файлов
    - Пропускает тесты если SKIP_INTEGRATION_TESTS=true
    - Предоставляет доступ к тестовым учетным данным
    """
    
    @classmethod
    def setUpClass(cls):
        """Загрузка конфигурации перед запуском тестов."""
        super().setUpClass()
        
        # Загружаем переменные окружения
        cls._load_environment()
        
        # Проверяем, нужно ли пропустить интеграционные тесты
        skip_tests = os.environ.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true'
        if skip_tests:
            raise unittest.SkipTest("Интеграционные тесты отключены (SKIP_INTEGRATION_TESTS=true)")
        
        # Загружаем тестовые данные
        cls.test_url = os.environ.get('B3_TEST_URL', 'https://app.test.oc.big3.ru')
        cls.test_username = os.environ.get('B3_TEST_USERNAME', 'admin')
        cls.test_password = os.environ.get('B3_TEST_PASSWORD', 'yt45dEkQ')
        cls.test_jwt_key = os.environ.get('B3_TEST_JWT_PRIVATE_KEY', '')
        cls.test_timeout = float(os.environ.get('B3_TEST_TIMEOUT', '30.0'))
        
    @classmethod
    def _load_environment(cls):
        """Загрузка переменных окружения из .env файлов."""
        # Пути к возможным .env файлам
        current_dir = Path(__file__).parent
        project_root = current_dir.parent.parent
        
        env_files = [
            current_dir / '.env',           # .env в директории интеграционных тестов
            project_root / '.env',          # .env в корне проекта
            project_root / '.env.test',     # .env.test в корне проекта
        ]
        
        # Загружаем первый найденный файл
        for env_file in env_files:
            if env_file.exists():
                load_dotenv(env_file)
                break
                
    def setUp(self):
        """Настройка перед каждым тестом."""
        super().setUp()
        # Можно добавить общую логику инициализации
        
    def tearDown(self):
        """Очистка после каждого теста."""
        super().tearDown()
        # Можно добавить общую логику очистки
        
    def get_test_client(self):
        """Получение настроенного клиента для тестов."""
        from b3sdk import B3Client
        return B3Client(
            base_url=self.test_url,
            username=self.test_username,
            password=self.test_password
        )
        
    def assertIntegrationTestEnabled(self):
        """Проверка что интеграционные тесты включены."""
        skip_tests = os.environ.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true'
        if skip_tests:
            self.skipTest("Интеграционные тесты отключены (SKIP_INTEGRATION_TESTS=true)")