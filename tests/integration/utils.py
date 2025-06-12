"""
Integration utilities для B3SDK tests.

Архитектурное решение:
- Compatibility layer с существующим кодом
- Bridge между old и new test infrastructure
- Centralized utility functions для integration testing
"""

import os
from typing import Dict, Any, Optional
from pathlib import Path


def is_network_available(url: str) -> bool:
    """
    Проверяет доступность сетевого ресурса.
    
    Args:
        url: URL для проверки
        
    Returns:
        True если ресурс доступен
    """
    try:
        import requests
        response = requests.get(url, timeout=5)
        return response.status_code < 500
    except:
        return False


def validate_test_config(config: Dict[str, Any]) -> bool:
    """
    Валидирует конфигурацию тестов.
    
    Args:
        config: Словарь с конфигурацией
        
    Returns:
        True если конфигурация валидна
    """
    required_keys = ['B3_TEST_URL', 'B3_TEST_USERNAME', 'B3_TEST_PASSWORD']
    
    for key in required_keys:
        if key not in config or not config[key]:
            return False
    
    return True


def setup_test_environment(defaults: Dict[str, str]) -> Dict[str, str]:
    """
    Настраивает окружение для тестов.
    
    Args:
        defaults: Дефолтные значения
        
    Returns:
        Словарь с настройками окружения
    """
    config = defaults.copy()
    
    # Загружаем из переменных окружения
    for key in config.keys():
        env_value = os.environ.get(key)
        if env_value:
            config[key] = env_value
    
    # Пробуем загрузить из .env файла
    env_file = Path(__file__).parent / '.env'
    if env_file.exists():
        try:
            with open(env_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        config[key.strip()] = value.strip()
        except Exception:
            pass
    
    return config


# Backward compatibility exports
__all__ = [
    'is_network_available',
    'validate_test_config', 
    'setup_test_environment'
]