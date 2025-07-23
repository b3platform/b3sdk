 Параметры интеграции

  Название интеграции: customer_ordersДиректория проекта: integration_customer_orders       

  Учетные данные

  Адрес сервера: {{sever_name}}  https://app.test.oc.big3.ru/
  Имя пользователя: {{username}}
  Пароль пользователя: {{password}}

  Структура набора данных

  Код dataset: customer_ordersНазвание: "Заказы клиентов"

  Поля:
  - order_id (text) - "Номер заказа" - уникальный идентификатор
  - customer_name (text) - "Имя клиента"
  - customer_email (text) - "Email клиента"
  - order_date (date_time) - "Дата заказа"
  - total_amount (float) - "Сумма заказа"
  - status (enum) - "Статус" - значения: ["active", "deleted"]
  - items (json) - "Товары в заказе" - массив объектов с полями: product_name,
  quantity, price
  - delivery_address (text) - "Адрес доставки"
  - is_paid (bool) - "Оплачен" - по умолчанию false
  - notes (text) - "Примечания"

  Задача

  Используя документацию B3SDK, создайте полнофункциональную интеграцию:

  1. Изучите руководства:
    - https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/guides/ai-assistant-gui     
  de.md
    - https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/guides/b3sdk-project-fr     
  om-scratch.md
  2. Создайте проект в директории integration_customer_orders со стандартной структурой     
  3. Настройте окружение с указанными учетными данными
  4. Создайте JSON схему для dataset customer_orders с описанными полями в папке проекта для наборов данных
  5. Используя эту схему создайте набор данных на сервере Платформы
  6. Реализуйте функционал:
    - Подключение к B3 Platform с указанными credentials
    - Создание тестовых объектов (минимум 5 примеров)
    - CRUD операции с заказами
    - Поиск объектов по дате создания

  Следуйте best practices из документации. Код должен быть production-ready.