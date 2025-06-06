#!/usr/bin/env python3
"""
Демонстрация различных способов авторизации в B3SDK.

Этот скрипт показывает все доступные методы авторизации:
1. Готовый Bearer токен (обратная совместимость)
2. Авторизация через логин/пароль
3. JWT сквозная авторизация
"""
import os
from b3sdk import B3Client, F, AuthenticationError, InvalidCredentialsError


def demo_token_auth():
    """Демонстрация авторизации с готовым токеном."""
    print("\n=== Авторизация с готовым Bearer токеном ===")
    
    # Способ 1: Старый API (обратная совместимость)
    client_old = B3Client(
        "https://api.big3.ru",
        token="your_bearer_token_here"
    )
    print("✓ Создан клиент старым способом")
    
    # Способ 2: Новый API через фабричный метод
    client_new = B3Client.from_token(
        "https://api.big3.ru",
        "your_bearer_token_here"
    )
    print("✓ Создан клиент новым способом")
    
    # Использование одинаково
    territories = client_new.dataset("territories")
    print("✓ Получен доступ к dataset 'territories'")


def demo_credentials_auth():
    """Демонстрация авторизации через логин/пароль."""
    print("\n=== Авторизация через логин/пароль ===")
    
    try:
        client = B3Client.from_credentials(
            base_url="https://api.big3.ru",
            username="user@example.com",
            password="password123"
        )
        print("✓ Создан клиент с авторизацией по логину/паролю")
        
        # Токен будет автоматически получен при первом запросе
        # и обновлен когда истечет
        territories = client.dataset("territories")
        
        # Пример запроса
        active_territories = territories.filter(
            F("status") == "active"
        ).limit(5).execute()
        
        print(f"✓ Найдено {len(active_territories)} активных территорий")
        
    except InvalidCredentialsError as e:
        print(f"✗ Ошибка: неверные учетные данные - {e}")
    except AuthenticationError as e:
        print(f"✗ Ошибка авторизации: {e}")


def demo_jwt_auth():
    """Демонстрация JWT сквозной авторизации."""
    print("\n=== JWT сквозная авторизация ===")
    
    # Подготовка JWT payload
    jwt_payload = {
        "user": {
            "esiaId": "5236456324-34534433",
            "email": "admin@example.com",
            "last_name": "Иванов",
            "first_name": "Иван",
            "middle_name": "Петрович"
        },
        "org": {
            "inn": "500100732251",
            "kpp": "773301001",
            "ogrn": "1117746358608",
            "short_name": "ООО Малинки",
            "full_name": "Общество с ограниченной ответственностью Малинки"
        },
        "roles": ["carrier_company", "reg_operator"]
    }
    
    # Загрузка приватного ключа (в реальном коде из файла или переменной окружения)
    private_key = """
-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC...
... ваш приватный ключ ...
-----END PRIVATE KEY-----
"""
    
    # Или загрузка из файла:
    # with open('private_key.pem', 'r') as f:
    #     private_key = f.read()
    
    # Или из переменной окружения:
    # private_key = os.environ.get('B3_PRIVATE_KEY')
    
    try:
        client = B3Client.from_jwt(
            base_url="https://api.big3.ru",
            jwt_payload=jwt_payload,
            private_key=private_key
        )
        print("✓ Создан клиент с JWT авторизацией")
        
        # JWT токен будет создан, подписан и обменян на системный токен
        # автоматически при первом запросе
        
        # Работа с datasets от имени организации
        waste_sites = client.dataset("waste_sites")
        org_sites = waste_sites.filter(
            F("org_inn") == jwt_payload["org"]["inn"]
        ).execute()
        
        print(f"✓ Найдено {len(org_sites)} объектов организации")
        
    except AuthenticationError as e:
        print(f"✗ Ошибка JWT авторизации: {e}")


def demo_error_handling():
    """Демонстрация обработки ошибок авторизации."""
    print("\n=== Обработка ошибок авторизации ===")
    
    # Пример 1: Неверный токен
    try:
        client = B3Client.from_token("https://api.big3.ru", "invalid_token")
        # Ошибка произойдет при первом запросе к API
        territories = client.dataset("territories").get(1)
    except AuthenticationError as e:
        print(f"✓ Перехвачена ошибка неверного токена: {e}")
    
    # Пример 2: Пустой токен
    try:
        client = B3Client.from_token("https://api.big3.ru", "")
    except ValueError as e:
        print(f"✓ Перехвачена ошибка пустого токена: {e}")
    
    # Пример 3: Отсутствие авторизации
    try:
        client = B3Client("https://api.big3.ru")  # Нет ни token, ни auth_provider
    except ValueError as e:
        print(f"✓ Перехвачена ошибка отсутствия авторизации: {e}")


def demo_advanced_usage():
    """Демонстрация продвинутого использования."""
    print("\n=== Продвинутое использование ===")
    
    # Настройка таймаутов и других параметров
    client = B3Client.from_credentials(
        base_url="https://api.big3.ru",
        username="user@example.com",
        password="password123",
        timeout=60.0,  # Увеличенный таймаут для больших запросов
        api_version="v2"  # Использование другой версии API
    )
    print("✓ Создан клиент с дополнительными параметрами")
    
    # Использование контекстного менеджера
    with B3Client.from_token("https://api.big3.ru", "token") as client:
        territories = client.dataset("territories")
        # Соединения будут автоматически закрыты при выходе
        print("✓ Используется контекстный менеджер")


def main():
    """Главная функция демонстрации."""
    print("=== B3SDK Authentication Demo ===")
    print("Демонстрация различных способов авторизации")
    
    # Базовые примеры
    demo_token_auth()
    demo_credentials_auth()
    demo_jwt_auth()
    
    # Обработка ошибок
    demo_error_handling()
    
    # Продвинутое использование
    demo_advanced_usage()
    
    print("\n✓ Демонстрация завершена!")
    print("\nДля использования в реальном проекте:")
    print("1. Замените URL на реальный адрес вашего API")
    print("2. Используйте реальные credentials или токены")
    print("3. Храните приватные ключи в безопасном месте")
    print("4. Используйте переменные окружения для чувствительных данных")


if __name__ == "__main__":
    main()