"""
Конфигурация для тестов B3SDK.

Этот модуль импортируется в начале тестовых сессий для настройки окружения.
"""
import warnings
import sys

# Подавление предупреждений
def configure_test_warnings():
    """Настройка фильтров предупреждений для тестов."""
    
    # ResourceWarning от незакрытых SSL соединений
    warnings.filterwarnings("ignore", category=ResourceWarning)
    
    # DeprecationWarning от автоматического mock режима
    warnings.filterwarnings("ignore", 
                           message="Автоматическое включение mock режима",
                           category=DeprecationWarning)
    
    # Предупреждения от httpx/h11
    warnings.filterwarnings("ignore", module="httpx")
    warnings.filterwarnings("ignore", module="h11")
    
    # Предупреждения от email модуля
    warnings.filterwarnings("ignore", module="email.feedparser")

# Настройка буферизации вывода
def configure_output_buffering():
    """Включение буферизации для контроля объёма вывода."""
    # Увеличиваем размер буфера
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout.reconfigure(line_buffering=False)
    if hasattr(sys.stderr, 'buffer'):
        sys.stderr.reconfigure(line_buffering=False)

# Автоматически применяем настройки при импорте
configure_test_warnings()
configure_output_buffering()