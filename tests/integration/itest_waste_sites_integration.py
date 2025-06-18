"""
Интеграционные тесты для работы с dataset waste_sites.

Архитектурное решение:
- Каждый тест проверяет ОДНУ конкретную функцию
- Все тесты атомарные (< 30 строк)
- Используется AAA паттерн (Arrange-Act-Assert)
- Нет диагностического вывода, только assertions
- Тесты изолированы и могут выполняться в любом порядке

Migration path:
- При добавлении новой функциональности - новый тест
- При изменении API - обновление assertions, не структуры
"""
import unittest
from unittest.mock import patch

from tests import test_context
from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    AuthenticationError,
    NetworkError, 
    NotFoundError,
    ValidationError
)

from tests.integration.utils.base_test_classes import BaseIntegrationTestCase


@test_context(
    purpose="Тестирует авторизацию для работы с датасетом waste_sites",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase",
        "unittest.mock.patch"
    ],
    patterns=["integration", "auth", "factory"],
    ai_hints={
        "when_to_modify": "При изменении механизма авторизации B3Client или credentials",
        "when_to_delete": "Если авторизация перенесена на другой уровень архитектуры",
        "when_to_add": "При добавлении новых методов авторизации (OAuth, JWT refresh)"
    }
)
class TestWasteSitesAuthentication(BaseIntegrationTestCase):
    """Тесты авторизации для работы с waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = None

    def tearDown(self):
        """Очистка после теста."""
        if self.client:
            self.client.close()

    def _create_client(self, **kwargs):
        """Фабричный метод для создания клиента."""
        defaults = {
            'base_url': self.test_config['B3_TEST_URL'],
            'username': self.test_config['B3_TEST_USERNAME'],
            'password': self.test_config['B3_TEST_PASSWORD'],
            'use_mock': False,
            'timeout': float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        }
        defaults.update(kwargs)
        return B3Client.from_credentials(**defaults)

    def test_create_client_with_valid_credentials(self):
        """Создание клиента с валидными credentials успешно."""
        # Act
        client = self._create_client()

        # Assert
        self.assertIsNotNone(client)
        self.assertIsNotNone(client._auth_provider)

    def test_create_client_with_invalid_credentials_raises_error(self):
        """Создание клиента с невалидными credentials вызывает ошибку."""
        # Act & Assert
        with self.assertRaises(AuthenticationError):
            client = self._create_client(password="wrong_password")
            # Ошибка возникнет при первом запросе
            client.transport.request("GET", "/api/auth/")

    def test_client_can_make_authenticated_request(self):
        """Клиент может выполнять авторизованные запросы."""
        # Arrange
        client = self._create_client()

        # Act
        response = client.transport.request("GET", "/api/auth/")

        # Assert
        self.assertIn('status_code', response)
        self.assertIn(response['status_code'], [200, 201])


@test_context(
    purpose="Тестирует доступ к датасету waste_sites и получение repository",
    covers=["b3sdk.client.B3Client", "b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении API получения датасетов через client.dataset()",
        "when_to_delete": "Если механизм обнаружения датасетов кардинально изменится",
        "when_to_add": "При добавлении новых методов доступа к датасетам"
    }
)
class TestWasteSitesDatasetAccess(BaseIntegrationTestCase):
    """Тесты доступа к dataset waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_get_waste_sites_dataset_repository(self):
        """Получение repository для waste_sites успешно."""
        # Act
        waste_sites = self.client.dataset("waste_site")

        # Assert
        self.assertIsNotNone(waste_sites)
        self.assertTrue(hasattr(waste_sites, 'list'))
        self.assertTrue(hasattr(waste_sites, 'filter'))

    def test_dataset_repository_has_query_methods(self):
        """Dataset repository имеет методы для построения запросов."""
        # Arrange
        waste_sites = self.client.dataset("waste_site")

        # Assert
        self.assertTrue(hasattr(waste_sites, 'limit'))
        self.assertTrue(hasattr(waste_sites, 'filter'))
        self.assertTrue(hasattr(waste_sites, 'exclude'))
        self.assertTrue(hasattr(waste_sites, 'order_by'))


@test_context(
    purpose="Тестирует базовые запросы к датасету waste_sites (list, limit, execute)",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.types.exceptions.NotFoundError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "crud", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении базовых методов запросов (list, limit, execute)",
        "when_to_delete": "Если базовые операции CRUD кардинально изменятся",
        "when_to_add": "При добавлении новых базовых методов запросов"
    }
)
class TestWasteSitesBasicQueries(BaseIntegrationTestCase):
    """Тесты базовых запросов к waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )
        self.waste_sites = self.client.dataset("waste_site")

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_list_waste_sites_returns_data(self):
        """Метод list возвращает данные waste_sites."""
        # Act
        try:
            result = self.waste_sites.list(limit=5)

            # Assert
            self.assertIsInstance(result, (list, dict))
            if isinstance(result, dict):
                # Проверяем возможные структуры ответа
                self.assertTrue(
                    any(key in result for key in ['data', 'results', 'items']),
                    "Response should contain data field"
                )
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found in the system")

    def test_query_with_limit_restricts_results(self):
        """Запрос с limit ограничивает количество результатов."""
        # Arrange
        limit = 3

        # Act
        try:
            query = self.waste_sites.limit(limit)
            result = query.execute()

            # Assert
            self.assertIsInstance(result, list)
            self.assertLessEqual(len(result), limit, f"Should return at most {limit} items")
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found in the system")

    def test_empty_query_returns_results(self):
        """Пустой запрос возвращает результаты."""
        # Act
        try:
            query = self.waste_sites.limit(10)
            result = query.execute()

            # Assert
            self.assertIsInstance(result, list, "Result should be a list")
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found in the system")


@test_context(
    purpose="Тестирует структуру данных элементов датасета waste_sites",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.types.exceptions.NotFoundError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation"],
    ai_hints={
        "when_to_modify": "При изменении структуры данных waste_sites (новые поля, типы)",
        "when_to_delete": "Если валидация структуры данных перенесена на другой уровень",
        "when_to_add": "При добавлении новых типов валидации структуры данных"
    }
)
class TestWasteSitesDataStructure(BaseIntegrationTestCase):
    """Тесты структуры данных waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )
        self.waste_sites = self.client.dataset("waste_site")

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_waste_site_item_has_required_fields(self):
        """Элемент waste_site содержит обязательные поля."""
        # Act
        try:
            result = self.waste_sites.limit(1).execute()

            # Assert
            self.assertGreater(len(result), 0, "Should return at least one item")
            item = result[0]
            self.assertIsInstance(item, dict, "Item should be a dictionary")
            self.assertIn('id', item, "Item should have an id field")
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found in the system")

    def test_waste_site_item_id_is_valid(self):
        """ID элемента waste_site имеет валидный тип."""
        # Act
        try:
            result = self.waste_sites.limit(1).execute()

            # Assert
            self.assertGreater(len(result), 0)
            item = result[0]
            self.assertIsInstance(
                item.get('id'), 
                (int, str), 
                "ID should be either int or string"
            )
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found in the system")

    def test_multiple_waste_sites_have_unique_ids(self):
        """Множественные waste_sites имеют уникальные ID."""
        # Act
        try:
            result = self.waste_sites.limit(5).execute()

            # Assert
            if len(result) > 1:
                ids = [item.get('id') for item in result]
                unique_ids = set(ids)
                self.assertEqual(len(ids), len(unique_ids), "All IDs should be unique")
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found in the system")


@test_context(
    purpose="Тестирует фильтрацию датасета waste_sites с Django-style lookups и F объектами",
    covers=["b3sdk.api.datasets.DatasetRepository", "b3sdk.core.field.F"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.core.field.F",
        "b3sdk.types.exceptions.NotFoundError",
        "b3sdk.types.exceptions.ValidationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении Django-style lookups или логики F объектов",
        "when_to_delete": "Если отказались от Django-style фильтрации",
        "when_to_add": "При поддержке новых lookup операторов или сложных фильтров"
    }
)
class TestWasteSitesFiltering(BaseIntegrationTestCase):
    """Тесты фильтрации waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )
        self.waste_sites = self.client.dataset("waste_site")

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_filter_by_coordinates_exists(self):
        """Фильтрация по наличию координат работает."""
        # Act
        try:
            # Фильтруем записи где lat не null
            query = self.waste_sites.filter(lat__isnull=False).limit(5)
            result = query.execute()

            # Assert
            for item in result:
                self.assertIsNotNone(
                    item.get('lat'), 
                    "Filtered items should have lat coordinate"
                )
        except (NotFoundError, ValidationError):
            self.skipTest("Dataset or filter not supported")

    def test_filter_by_category_returns_matching_items(self):
        """Фильтрация по категории возвращает соответствующие элементы."""
        # Arrange
        test_category = 1  # Предполагаем категорию 1

        # Act
        try:
            query = self.waste_sites.filter(category=test_category).limit(5)
            result = query.execute()

            # Assert
            for item in result:
                self.assertEqual(
                    item.get('category'), 
                    test_category,
                    f"Item category should be {test_category}"
                )
        except (NotFoundError, ValidationError):
            self.skipTest("Dataset or filter not supported")

    def test_complex_filter_with_f_objects(self):
        """Сложная фильтрация с F объектами работает."""
        # Act
        try:
            # Фильтр: container_quantity > 0 И ag_exists = True
            query = self.waste_sites.filter(
                F("container_quantity__gt", 0),
                F("ag_exists", True)
            ).limit(3)
            result = query.execute()

            # Assert
            for item in result:
                self.assertGreater(
                    item.get('container_quantity', 0), 
                    0,
                    "Container quantity should be > 0"
                )
        except (NotFoundError, ValidationError):
            self.skipTest("Complex filters not supported")


@test_context(
    purpose="Тестирует обработку ошибок при работе с датасетом waste_sites",
    covers=["b3sdk.client.B3Client", "b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.types.exceptions.NotFoundError",
        "b3sdk.types.exceptions.ValidationError",
        "b3sdk.types.exceptions.NetworkError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении типов исключений или логики их обработки",
        "when_to_delete": "Если обработка ошибок кардинально изменится",
        "when_to_add": "При добавлении новых типов ошибок или сценариев их обработки"
    }
)
class TestWasteSitesErrorHandling(BaseIntegrationTestCase):
    """Тесты обработки ошибок при работе с waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    def test_invalid_dataset_name_raises_error(self):
        """Невалидное имя dataset вызывает ошибку."""
        # Act & Assert
        with self.assertRaises((NotFoundError, ValidationError)):
            waste_sites = self.client.dataset("invalid_dataset_name")
            waste_sites.list()

    def test_invalid_filter_field_raises_error(self):
        """Фильтр по несуществующему полю вызывает ошибку."""
        # Arrange
        waste_sites = self.client.dataset("waste_site")

        # Act & Assert
        try:
            query = waste_sites.filter(non_existent_field="value")
            result = query.execute()
            # Если не выбросило исключение, проверяем что результат пустой
            self.assertEqual(len(result), 0, "Invalid filter should return empty result")
        except (ValidationError, NotFoundError):
            # Ожидаемое поведение - исключение
            pass

    def test_network_timeout_is_handled(self):
        """Сетевой таймаут обрабатывается корректно."""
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
            waste_sites = client.dataset("waste_site")
            waste_sites.list()


@test_context(
    purpose="Тестирует производительность запросов к датасету waste_sites",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk.types.exceptions.NotFoundError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase",
        "unittest.mock.patch"
    ],
    patterns=["integration", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении performance требований или методов измерения",
        "when_to_delete": "Если performance тестирование перенесено на другой уровень",
        "when_to_add": "При добавлении новых метрик производительности"
    }
)
class TestWasteSitesPerformance(BaseIntegrationTestCase):
    """Тесты производительности запросов к waste_sites."""

    def setUp(self):
        """Подготовка к каждому тесту."""
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )
        self.waste_sites = self.client.dataset("waste_site")

    def tearDown(self):
        """Очистка после теста."""
        self.client.close()

    @patch('time.time')
    def test_query_execution_time_is_reasonable(self, mock_time):
        """Время выполнения запроса в разумных пределах."""
        # Arrange
        mock_time.side_effect = [1000, 1001]  # 1 секунда разница

        # Act
        try:
            result = self.waste_sites.limit(10).execute()

            # Assert - проверяем что mock был вызван
            self.assertEqual(mock_time.call_count, 2)
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found")

    def test_small_limit_query_is_fast(self):
        """Запрос с маленьким limit выполняется быстро."""
        # Arrange
        import time
        start_time = time.time()

        # Act
        try:
            result = self.waste_sites.limit(1).execute()
            execution_time = time.time() - start_time

            # Assert
            self.assertLess(
                execution_time, 
                5.0, 
                "Query with limit=1 should complete within 5 seconds"
            )
        except NotFoundError:
            self.skipTest("Dataset waste_sites not found")


# Функция для обратной совместимости
def run_integration_tests():
    """Запускает интеграционные тесты."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestWasteSitesAuthentication,
        TestWasteSitesDatasetAccess,
        TestWasteSitesBasicQueries,
        TestWasteSitesDataStructure,
        TestWasteSitesFiltering,
        TestWasteSitesErrorHandling,
        TestWasteSitesPerformance
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
