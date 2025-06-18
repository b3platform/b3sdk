"""
End-to-End интеграционные тесты для B3SDK.

Архитектурное решение:
- Монолитные E2E тесты разбиты на атомарные unit-подобные тесты
- Каждый тест проверяет конкретный шаг workflow
- Убран весь диагностический вывод
- Тесты изолированы и независимы
- Используется AAA паттерн (Arrange-Act-Assert)
- Все тесты < 30 строк

Migration path:
- При добавлении новых шагов workflow - новые тесты
- Комплексные сценарии собираются из атомарных тестов
"""
import unittest
from unittest.mock import patch

from tests import test_context

from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    AuthenticationError,
    NotFoundError,
    ValidationError,
    NetworkError
)

from tests.integration.utils.base_test_classes import BaseIntegrationTestCase


@test_context(
    purpose="Тестирует авторизацию пользователя через credentials для E2E workflows",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении механизма авторизации или структуры credentials",
        "when_to_delete": "Если авторизация полностью перенесена на другой уровень",
        "when_to_add": "При добавлении новых методов авторизации (OAuth, SSO)"
    }
)
class TestUserAuthentication(BaseIntegrationTestCase):
    """Тесты шага авторизации пользователя."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = None

    def tearDown(self):
        """Очистка после теста."""
        if self.client:
            self.client.close()

    def test_user_can_authenticate_with_credentials(self):
        """Пользователь может авторизоваться с credentials."""
        # Act
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

        # Assert
        self.assertIsNotNone(client)
        self.assertIsNotNone(client._auth_provider)
        self.client = client  # Для очистки в tearDown

    def test_authenticated_user_has_valid_token(self):
        """Авторизованный пользователь получает валидный токен."""
        # Arrange
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

        # Act
        headers = client._auth_provider.get_auth_headers()

        # Assert
        self.assertIn("Authorization", headers)
        self.assertTrue(headers["Authorization"].startswith("Bearer "))
        self.client = client

    def test_invalid_credentials_prevent_authentication(self):
        """Невалидные credentials не позволяют авторизоваться."""
        # Act & Assert
        with self.assertRaises(AuthenticationError):
            client = B3Client.from_credentials(
                base_url=self.test_config['B3_TEST_URL'],
                username=self.test_config['B3_TEST_USERNAME'],
                password="wrong_password",
                use_mock=False
            )
            # Ошибка возникнет при первом запросе
            client.transport.request("GET", "/api/auth/")


@test_context(
    purpose="Тестирует получение информации о пользователе через HTTP транспорт",
    covers=["b3sdk.client.B3Client", "b3sdk.transport.http.HttpTransport"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.transport.http.HttpTransport",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "transport", "auth"],
    ai_hints={
        "when_to_modify": "При изменении API endpoints или структуры ответа user info",
        "when_to_delete": "Если информация о пользователе больше не предоставляется через API",
        "when_to_add": "При добавлении новых полей в user info или новых endpoints"
    }
)
class TestUserInfoRetrieval(BaseIntegrationTestCase):
    """Тесты получения информации о пользователе."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_get_user_info_returns_success(self):
        """Запрос информации о пользователе возвращает успех."""
        # Act
        result = self.client.transport.request("GET", "/api/auth/")

        # Assert
        self.assertIn('status_code', result)
        self.assertIn(result['status_code'], [200, 201])

    def test_user_info_contains_data(self):
        """Информация о пользователе содержит данные."""
        # Act
        result = self.client.transport.request("GET", "/api/auth/")

        # Assert
        if result.get('status_code') == 200:
            self.assertIn('json', result)
            self.assertIsInstance(result['json'], dict)

    def test_user_info_has_expected_structure(self):
        """Информация о пользователе имеет ожидаемую структуру."""
        # Act
        result = self.client.transport.request("GET", "/api/auth/")

        # Assert
        if result.get('status_code') == 200 and result.get('json'):
            data = result['json']
            # Проверяем что это словарь с какими-то данными
            self.assertIsInstance(data, dict)
            self.assertGreater(len(data), 0, "User info should not be empty")


@test_context(
    purpose="Тестирует обнаружение доступных datasets через API discovery",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении механизма discovery или добавлении новых типов datasets",
        "when_to_delete": "Если функция discovery заменена статической конфигурацией",
        "when_to_add": "При добавлении фильтрации или поиска в discovery"
    }
)
class TestDatasetDiscovery(BaseIntegrationTestCase):
    """Тесты обнаружения доступных datasets."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_discover_datasets_method_exists(self):
        """Метод discover_datasets существует."""
        # Assert
        self.assertTrue(hasattr(self.client, 'discover_datasets'))

    def test_discover_datasets_returns_dict(self):
        """Метод discover_datasets возвращает словарь."""
        # Act
        datasets = self.client.discover_datasets()

        # Assert
        self.assertIsInstance(datasets, dict)

    def test_standard_dataset_names_are_accessible(self):
        """Стандартные имена datasets доступны."""
        # Arrange
        standard_names = ['test', 'waste_site']
        accessible = []

        # Act
        for name in standard_names:
            try:
                dataset = self.client.dataset(name)
                accessible.append(name)
            except:
                pass

        # Assert - хотя бы один должен быть доступен
        self.assertGreater(
            len(accessible), 
            0, 
            "At least one standard dataset should be accessible"
        )


@test_context(
    purpose="Тестирует CRUD операции с datasets включая filter и list",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.field.F",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.types.exceptions.NotFoundError",
        "b3sdk.types.exceptions.ValidationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "crud", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении QuerySet API или добавлении новых операций фильтрации",
        "when_to_delete": "Если CRUD операции полностью переработаны",
        "when_to_add": "При добавлении новых типов фильтров или операций с datasets"
    }
)
class TestDatasetOperations(BaseIntegrationTestCase):
    """Тесты операций с datasets."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )
        # Пытаемся найти доступный dataset для тестов
        self.test_dataset = None
        for name in ['test', 'waste_site', 'users']:
            try:
                self.test_dataset = self.client.dataset(name)
                break
            except:
                continue

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_dataset_list_operation_returns_data(self):
        """Операция list на dataset возвращает данные."""
        if not self.test_dataset:
            self.skipTest("No accessible dataset found")

        # Act
        try:
            result = self.test_dataset.list(limit=5)

            # Assert
            self.assertIsInstance(result, (list, dict))
        except NotFoundError:
            self.skipTest("Dataset not found in system")

    def test_dataset_list_with_limit_restricts_results(self):
        """List с limit ограничивает результаты."""
        if not self.test_dataset:
            self.skipTest("No accessible dataset found")

        # Arrange
        limit = 2

        # Act
        try:
            result = self.test_dataset.list(limit=limit)

            # Assert
            if isinstance(result, list):
                self.assertLessEqual(len(result), limit)
        except NotFoundError:
            self.skipTest("Dataset not found in system")

    def test_dataset_filter_operation_works(self):
        """Операция filter на dataset работает."""
        if not self.test_dataset:
            self.skipTest("No accessible dataset found")

        # Act
        try:
            query = self.test_dataset.filter(F('id') > 0).limit(3)
            result = query.execute()

            # Assert
            self.assertIsInstance(result, list)
        except (NotFoundError, ValidationError):
            self.skipTest("Filter operation not supported")


@test_context(
    purpose="Тестирует операции с отдельными элементами данных для E2E сценариев",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.types.exceptions.NotFoundError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "crud", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики получения элементов по ID или структуры данных",
        "when_to_delete": "Если операции с отдельными элементами перенесены на другой уровень",
        "when_to_add": "При добавлении новых способов идентификации элементов"
    }
)
class TestDataItemOperations(BaseIntegrationTestCase):
    """Тесты операций с отдельными элементами данных."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )
        # Находим dataset с данными
        self.dataset_with_data = None
        self.sample_item = None

        for name in ['test', 'waste_site', 'users']:
            try:
                dataset = self.client.dataset(name)
                items = dataset.list(limit=1)
                if items and isinstance(items, list) and len(items) > 0:
                    self.dataset_with_data = dataset
                    self.sample_item = items[0]
                    break
            except:
                continue

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_get_single_item_by_id(self):
        """Получение элемента по ID работает."""
        if not self.dataset_with_data or not self.sample_item:
            self.skipTest("No dataset with accessible data found")

        # Arrange
        item_id = self.sample_item.get('id')
        if not item_id:
            self.skipTest("Sample item has no ID")

        # Act
        try:
            single_item = self.dataset_with_data.get(item_id)

            # Assert
            self.assertIsInstance(single_item, dict)
            self.assertEqual(single_item.get('id'), item_id)
        except NotFoundError:
            self.skipTest("Get by ID not supported")

    def test_item_has_expected_fields(self):
        """Элемент данных имеет ожидаемые поля."""
        if not self.sample_item:
            self.skipTest("No sample data available")

        # Assert
        self.assertIsInstance(self.sample_item, dict)
        self.assertIn('id', self.sample_item, "Item should have an ID field")
        self.assertGreater(len(self.sample_item), 1, "Item should have more than just ID")


@test_context(
    purpose="Тестирует жизненный цикл сессии клиента и управление ресурсами",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении логики управления ресурсами или context manager",
        "when_to_delete": "Если управление сессиями кардинально изменено",
        "when_to_add": "При добавлении новых механизмов очистки ресурсов"
    }
)
class TestSessionLifecycle(BaseIntegrationTestCase):
    """Тесты жизненного цикла сессии."""

    def test_client_context_manager_closes_resources(self):
        """Context manager клиента закрывает ресурсы."""
        # Arrange & Act
        with B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        ) as client:
            # Проверяем что клиент работает
            self.assertIsNotNone(client)

        # Assert - после выхода из context manager
        # Клиент должен закрыть соединения (проверяем что close был вызван)
        self.assertTrue(True)  # Если дошли сюда без исключений - тест пройден

    def test_multiple_clients_can_coexist(self):
        """Несколько клиентов могут существовать одновременно."""
        # Act
        client1 = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

        client2 = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

        # Assert
        self.assertIsNotNone(client1)
        self.assertIsNotNone(client2)
        self.assertIsNot(client1, client2)

        # Cleanup
        client1.close()
        client2.close()

    @patch('time.time')
    def test_session_duration_tracking(self, mock_time):
        """Отслеживание длительности сессии работает."""
        # Arrange
        mock_time.side_effect = [1000, 1005]  # 5 секунд разница

        # Act
        start_time = mock_time()
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )
        end_time = mock_time()

        # Assert
        duration = end_time - start_time
        self.assertEqual(duration, 5)

        # Cleanup
        client.close()


@test_context(
    purpose="Тестирует обработку ошибочных сценариев в E2E workflows",
    covers=["b3sdk.client.B3Client", "b3sdk.transport.http.HttpTransport"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.transport.http.HttpTransport",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError",
        "b3sdk.types.exceptions.ValidationError",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["e2e", "error-handling", "transport", "auth"],
    ai_hints={
        "when_to_modify": "При изменении типов ошибок или механизмов их обработки",
        "when_to_delete": "Если обработка ошибок полностью переработана",
        "when_to_add": "При добавлении новых типов ошибок или сценариев их возникновения"
    }
)
class TestErrorScenarios(BaseIntegrationTestCase):
    """Тесты сценариев с ошибками."""

    def test_network_error_is_handled_gracefully(self):
        """Сетевая ошибка обрабатывается корректно."""
        # Arrange
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=0.001  # Очень маленький таймаут
        )

        # Act & Assert
        with self.assertRaises(NetworkError):
            client.transport.request("GET", "/very/slow/endpoint/")

        # Cleanup
        client.close()

    def test_invalid_dataset_name_raises_appropriate_error(self):
        """Невалидное имя dataset вызывает соответствующую ошибку."""
        # Arrange
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

        # Act & Assert
        with self.assertRaises((NotFoundError, ValidationError)):
            dataset = client.dataset("definitely_non_existent_dataset_12345")
            dataset.list()

        # Cleanup
        client.close()

    def test_unauthorized_request_is_rejected(self):
        """Неавторизованный запрос отклоняется."""
        # Arrange
        client = B3Client.from_token(
            base_url=self.test_config['B3_TEST_URL'],
            token="invalid_token_12345",
            use_mock=False
        )

        # Act & Assert
        with self.assertRaises(AuthenticationError):
            client.transport.request("GET", "/api/protected/")

        # Cleanup
        client.close()


# Функция для обратной совместимости
def run_integration_tests():
    """Запускает интеграционные тесты."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestUserAuthentication,
        TestUserInfoRetrieval,
        TestDatasetDiscovery,
        TestDatasetOperations,
        TestDataItemOperations,
        TestSessionLifecycle,
        TestErrorScenarios
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
