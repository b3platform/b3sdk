"""
Общая конфигурация для тестов B3SDK.

Этот файл автоматически загружается при запуске тестов
и настраивает окружение.
"""
import sys
import os
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Загружаем переменные окружения из .env файла
def load_env():
    """Загрузка переменных окружения из .env файла."""
    env_file = project_root / '.env'
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()

# Загружаем переменные окружения при импорте
load_env()

# Устанавливаем mock режим по умолчанию для unit тестов
if 'B3SDK_USE_MOCK_TRANSPORT' not in os.environ:
    os.environ['B3SDK_USE_MOCK_TRANSPORT'] = 'true'