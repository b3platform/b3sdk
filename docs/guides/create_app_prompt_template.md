# Создание интеграции B3SDK: customer_orders

## Параметры интеграции

**Название интеграции:** `customer_orders`  
**Директория проекта:** `integration_customer_orders`

## Учетные данные

```bash
# Содержимое файла .env
B3_API_URL=https://app.test.oc.big3.ru/
B3_USERNAME=demo_user@example.com
B3_PASSWORD=DemoPass2024!
B3SDK_DATASET_PATHS=./datasets
```

## Структура набора данных

**Код dataset:** `customer_orders`  
**Название:** "Заказы клиентов"

**Поля:**
- `order_id` (text) - "Номер заказа" - уникальный идентификатор
- `customer_name` (text) - "Имя клиента"
- `customer_email` (text) - "Email клиента"
- `order_date` (date_time) - "Дата заказа"
- `total_amount` (float) - "Сумма заказа"
- `status` (enum) - "Статус" - значения: ["new", "processing", "shipped", "delivered", "cancelled"]
- `items` (json) - "Товары в заказе" - массив объектов с полями: product_name, quantity, price
- `delivery_address` (text) - "Адрес доставки"
- `is_paid` (bool) - "Оплачен" - по умолчанию false
- `notes` (text) - "Примечания"

## Задача

Создайте интеграцию для работы с заказами клиентов через B3SDK:

1. **Создайте проект** в директории `integration_customer_orders` со стандартной структурой:
   - Создайте файл `requirements.txt` с содержимым:
     ```
     --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
     
     b3sdk
     python-dotenv>=1.0.0
     ```
   - Установите зависимости:
     ```bash
     pip install -r requirements.txt
     ```

3. **Настройте окружение** с указанными учетными данными:
   - Создайте файл `.env` в корне проекта с содержимым из раздела выше
   - Убедитесь, что `B3SDK_DATASET_PATHS=./datasets` для поиска схем

4. **Создайте JSON схему** для dataset `customer_orders`:
   - Создайте файл `datasets/customer_orders.json`
   - Используйте структуру полей из раздела выше

5. **Реализуйте функционал:**
   - Подключение к B3 Platform с указанными credentials
   - Создание тестовых заказов (минимум 5 примеров с разными статусами)
   - CRUD операции с заказами
   - Фильтрация заказов по статусу и дате
   - Расчет общей суммы заказов за период
   - Обновление статусов заказов

6. **Запустите и протестируйте** все операции

## Документация для справки

При выполнении задачи используйте следующие руководства:
- **[AI Assistant Guide](https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/guides/ai-assistant-guide.md)** - для понимания API и основных паттернов B3SDK
- **[Project from Scratch Guide](https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/guides/b3sdk-project-from-scratch.md)** - для пошаговой структуры проекта

Обращайтесь к документации по мере необходимости для уточнения деталей реализации.

---

## Примеры других интеграций (измените параметры выше):

### Пример 1: Управление инвентарем
```
Название: inventory_management
Dataset: warehouse_items
Поля: item_code, item_name, quantity, location, last_updated
```

### Пример 2: CRM контакты
```
Название: crm_contacts
Dataset: contacts
Поля: contact_id, full_name, company, phone, email, lead_status
```

### Пример 3: Трекер задач
```
Название: task_tracker
Dataset: project_tasks
Поля: task_id, title, description, assignee, priority, due_date, status
```