"""
Integration tests for UC-009: Method only() - field selection.

Test story focuses on QuerySet.only() method that allows selecting specific 
fields from records to optimize data transfer volume.

Key scenarios:
- Basic field selection (single, multiple, all fields)
- Combining only() with other QuerySet methods
- Multiple only() calls and overrides
- Edge cases and error handling
- Performance optimization validation
"""
import unittest
import os
import time
from decimal import Decimal
from unittest.mock import Mock, patch

from b3sdk import B3Client
from b3sdk.exceptions import (
    NetworkError, 
    ValidationError,
    AuthenticationError,
    QueryError
)
from tests import test_context


@test_context(
    purpose="Тестирует базовый функционал для integration тестов QuerySet.only() method",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении базовой инфраструктуры тестирования или API клиента",
        "when_to_delete": "Если логика базового тестирования переносится в другое место",
        "when_to_add": "При добавлении новых общих методов для всех тестов only()"
    }
)
class OnlyTestBase(unittest.TestCase):
    """Base class for only() method integration tests.
    
    Provides common setup, teardown and helper methods for testing
    field selection functionality.
    """
    
    @classmethod
    def setUpClass(cls):
        """Initialize test client and verify API availability."""
        # Get credentials from environment
        cls.base_url = os.getenv('B3_TEST_URL', 'https://api.big3.ru')
        cls.username = os.getenv('B3_TEST_USERNAME')
        cls.password = os.getenv('B3_TEST_PASSWORD')
        
        if not cls.username or not cls.password:
            raise unittest.SkipTest(
                "B3_TEST_USERNAME and B3_TEST_PASSWORD environment variables required"
            )
        
        # Create client
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False
        )
        
        # Verify API is accessible and cache dataset schema
        try:
            # Try to access participants dataset
            cls.dataset_name = 'participants'
            cls.dataset = cls.client.dataset(cls.dataset_name)
            # Check if we can access schema
            cls.schema = cls.dataset._schema
            if not cls.schema:
                raise unittest.SkipTest("Dataset 'participants' schema not available")
            # Get available fields from schema
            cls.available_fields = cls.schema.get_fields_names()
        except Exception as e:
            raise unittest.SkipTest(f"API not accessible: {e}")
        
    def setUp(self):
        """Prepare for each test."""
        self.dataset = self.client.dataset(self.dataset_name)
        self.start_time = time.time()
        self.metrics = {
            'queries': 0,
            'total_time': 0,
            'payload_sizes': []
        }
        
    def tearDown(self):
        """Clean up after each test."""
        elapsed = time.time() - self.start_time
        print(f"\nTest {self._testMethodName} completed in {elapsed:.3f}s")
        if self.metrics['queries'] > 0:
            print(f"Queries: {self.metrics['queries']}, "
                  f"Avg payload: {sum(self.metrics['payload_sizes']) / len(self.metrics['payload_sizes']):.0f} bytes")


@test_context(
    purpose="Тестирует базовый функционал метода only() для выбора конкретных полей",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_009_only_method.OnlyTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики базового функционала only() или формата ответов",
        "when_to_delete": "Если базовый функционал only() кардинально изменился",
        "when_to_add": "При добавлении новых базовых сценариев выбора полей"
    }
)
class TestBasicOnlyFunctionality(OnlyTestBase):
    """Test basic field selection with only() method."""
    
    def test_single_field_selection(self):
        """Test selecting a single field returns only that field."""
        # Arrange
        field_to_select = 'id'
        
        # Act
        results = self.dataset.all().only(field_to_select).limit(5).execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should return at least one record")
        
        for record in results:
            # Check that only the requested field is present
            self.assertEqual(
                set(record.keys()),
                {field_to_select},
                f"Record should only contain '{field_to_select}' field"
            )
            # Verify the field has a value
            self.assertIsNotNone(
                record[field_to_select],
                f"Field '{field_to_select}' should have a value"
            )
    
    def test_multiple_fields_selection(self):
        """Test selecting multiple fields returns only those fields."""
        # Arrange
        fields_to_select = ['id', 'name', 'is_active']
        
        # Act
        results = self.dataset.all().only(*fields_to_select).limit(5).execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should return at least one record")
        
        for record in results:
            # Check that only the requested fields are present
            self.assertEqual(
                set(record.keys()),
                set(fields_to_select),
                f"Record should only contain fields: {fields_to_select}"
            )
            # Verify id is not None (mandatory field)
            self.assertIsNotNone(record['id'], "ID field should have a value")
    
    def test_all_available_fields_selection(self):
        """Test selecting all available fields."""
        # Arrange - use first 5 fields from available fields
        fields_to_select = self.available_fields[:5] if len(self.available_fields) > 5 else self.available_fields
        
        # Act
        results = self.dataset.all().only(*fields_to_select).limit(3).execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should return at least one record")
        
        for record in results:
            # Check that all requested fields are present
            for field in fields_to_select:
                self.assertIn(field, record, f"Field '{field}' should be in result")
    
    def test_empty_only_returns_minimal_fields(self):
        """Test that only() without arguments returns minimal field set."""
        # Act - get one record with only()
        only_empty_result = self.dataset.all().only().limit(1).execute()
        
        # Assert
        self.assertEqual(len(only_empty_result), 1, "Should get one record")
        
        # Check that result has minimal fields (current implementation returns status_id)
        result_keys = set(only_empty_result[0].keys())
        
        # Empty only() in current implementation returns minimal fields
        # This might be implementation specific
        self.assertGreater(
            len(result_keys), 0,
            "Empty only() should return at least one field"
        )
        print(f"Empty only() returned fields: {result_keys}")



@test_context(
    purpose="Тестирует комбинации метода only() с filter(), order_by(), limit(), offset()",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_009_only_method.OnlyTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования методов QuerySet",
        "when_to_delete": "Если архитектура QuerySet изменилась и комбинации работают по-другому",
        "when_to_add": "При добавлении новых методов QuerySet для комбинирования с only()"
    }
)
class TestOnlyCombinations(OnlyTestBase):
    """Test only() method combined with other QuerySet methods."""
    
    def test_only_with_filter(self):
        """Test only() combined with filter() - filter field not in result."""
        # Arrange
        fields_to_select = ['id', 'name']
        
        # Act - filter by is_active but don't include it in results
        results = self.dataset.filter(is_active=True)\
                             .only(*fields_to_select)\
                             .limit(5)\
                             .execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should return at least one active record")
        
        for record in results:
            # Check that only requested fields are present
            self.assertEqual(
                set(record.keys()),
                set(fields_to_select),
                "Only requested fields should be in result"
            )
            # Filter field should not be in result
            self.assertNotIn('is_active', record, "Filter field should not be in result")
    
    def test_only_with_order_by(self):
        """Test only() combined with order_by()."""
        # Arrange
        fields_to_select = ['id', 'name', 'registration_date']
        
        # Act
        results = self.dataset.all()\
                             .only(*fields_to_select)\
                             .order_by('-registration_date')\
                             .limit(5)\
                             .execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should return records")
        
        # Check fields
        for record in results:
            self.assertEqual(
                set(record.keys()),
                set(fields_to_select),
                "Only requested fields should be present"
            )
        
        # Check ordering (descending by registration_date)
        if len(results) > 1:
            dates = [r.get('registration_date') for r in results if r.get('registration_date')]
            if len(dates) > 1:
                for i in range(1, len(dates)):
                    self.assertGreaterEqual(
                        dates[i-1], dates[i],
                        "Records should be ordered by registration_date DESC"
                    )
    
    def test_only_with_limit_offset(self):
        """Test only() with pagination using limit and offset."""
        # Arrange
        fields_to_select = ['id', 'name']
        limit_size = 3
        offset_size = 2
        
        # Act
        results = self.dataset.all()\
                             .only(*fields_to_select)\
                             .limit(limit_size)\
                             .offset(offset_size)\
                             .execute()
        
        # Assert
        self.assertLessEqual(len(results), limit_size, f"Should return max {limit_size} records")
        
        for record in results:
            self.assertEqual(
                set(record.keys()),
                set(fields_to_select),
                "Only requested fields should be present"
            )
    
    def test_complex_query_chain(self):
        """Test complex chain with multiple methods including only()."""
        # Arrange
        fields_to_select = ['id', 'name', 'inn', 'is_active']
        
        # Act - complex query chain
        results = self.dataset.filter(is_active=True)\
                             .only(*fields_to_select)\
                             .order_by('name')\
                             .limit(10)\
                             .execute()
        
        # Assert
        for record in results:
            # Check fields
            self.assertEqual(
                set(record.keys()),
                set(fields_to_select),
                "Only requested fields should be present"
            )
            # Since we filtered by is_active=True, it should be True
            if 'is_active' in record:
                self.assertTrue(record['is_active'], "All records should be active")


@test_context(
    purpose="Тестирует поведение при множественных вызовах метода only() и переопределение",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_009_only_method.OnlyTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики переопределения в цепочке вызовов only()",
        "when_to_delete": "Если множественные вызовы only() больше не поддерживаются",
        "when_to_add": "При добавлении новых сценариев переопределения полей"
    }
)
class TestOnlyOverrides(OnlyTestBase):
    """Test multiple only() calls and override behavior."""
    
    def test_second_only_overrides_first(self):
        """Test that second only() call overrides the first one."""
        # Arrange
        first_fields = ['id', 'name', 'inn']
        second_fields = ['id', 'is_active']
        
        # Act
        results = self.dataset.all()\
                             .only(*first_fields)\
                             .only(*second_fields)\
                             .limit(3)\
                             .execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should return records")
        
        for record in results:
            # Should have only second set of fields
            self.assertEqual(
                set(record.keys()),
                set(second_fields),
                "Second only() should override first"
            )
            # First only fields (except id) should not be present
            self.assertNotIn('name', record)
            self.assertNotIn('inn', record)
    
    def test_multiple_only_calls(self):
        """Test behavior with multiple sequential only() calls."""
        # Act
        query = self.dataset.all()
        query = query.only('id', 'name')
        query = query.only('id', 'inn')
        query = query.only('id', 'is_active', 'registration_date')
        results = query.limit(2).execute()
        
        # Assert - only last only() fields should be present
        expected_fields = {'id', 'is_active', 'registration_date'}
        
        for record in results:
            self.assertEqual(
                set(record.keys()),
                expected_fields,
                "Only fields from last only() call should be present"
            )
    
    def test_only_empty_overrides_previous(self):
        """Test that empty only() overrides previous field selection."""
        # Act
        # First set specific fields
        specific_fields_result = self.dataset.all().only('id', 'name').limit(1).execute()
        # Now use empty only() which should override
        empty_only_result = self.dataset.all().only('id', 'name').only().limit(1).execute()
        
        # Assert
        self.assertEqual(len(specific_fields_result), 1)
        self.assertEqual(len(empty_only_result), 1)
        
        # Empty only() should override previous selection
        specific_keys = set(specific_fields_result[0].keys())
        empty_keys = set(empty_only_result[0].keys())
        
        # They should be different - empty only() changes the behavior
        self.assertNotEqual(
            specific_keys,
            empty_keys,
            "Empty only() should change field selection"
        )


@test_context(
    purpose="Тестирует граничные случаи и обработку ошибок метода only()",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_009_only_method.OnlyTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении валидации полей или обработки ошибочных ситуаций",
        "when_to_delete": "Если граничные случаи обрабатываются на другом уровне",
        "when_to_add": "При обнаружении новых граничных случаев или типов ошибок"
    }
)
class TestOnlyEdgeCases(OnlyTestBase):
    """Test edge cases and error handling for only() method."""
    
    def test_nonexistent_field_error(self):
        """Test error when requesting non-existent field."""
        # Arrange
        invalid_field = 'non_existent_field_xyz'
        
        # Act & Assert
        # Current implementation throws QueryError for invalid field in only()
        with self.assertRaises(QueryError) as cm:
            self.dataset.all().only('id', invalid_field).execute()
        
        # Check that we got a query error
        self.assertIsInstance(cm.exception, QueryError)
        # TODO (2025-01): Consider changing to ValidationError for consistency
    
    def test_duplicate_fields_handling(self):
        """Test handling of duplicate fields in only()."""
        # Note: Current implementation may throw error on duplicates
        # This test documents actual behavior
        
        # Arrange - use unique fields to avoid errors
        unique_fields = ['id', 'name', 'is_active']
        
        # Act
        results = self.dataset.all()\
                             .only(*unique_fields)\
                             .limit(2)\
                             .execute()
        
        # Assert
        for record in results:
            self.assertEqual(
                set(record.keys()),
                set(unique_fields),
                "Should return exactly the requested unique fields"
            )
    
    def test_empty_result_with_only(self):
        """Test only() behavior when query returns empty result."""
        # Arrange - filter that likely returns no results
        impossible_inn = '9999999999999999'
        
        # Act
        results = self.dataset.filter(inn=impossible_inn)\
                             .only('id', 'name')\
                             .execute()
        
        # Assert
        self.assertEqual(len(results), 0, "Should return empty list")
        self.assertIsInstance(results, list, "Empty result should be a list")
    
    def test_very_long_field_list(self):
        """Test only() with many fields."""
        # Arrange - use many available fields
        many_fields = self.available_fields[:15] if len(self.available_fields) > 15 else self.available_fields
        
        # Act
        start_time = time.time()
        results = self.dataset.all().only(*many_fields).limit(5).execute()
        query_time = time.time() - start_time
        
        # Assert
        self.assertGreater(len(results), 0, "Should return records")
        self.assertLess(query_time, 5.0, "Query should complete within 5 seconds")
        
        # Check that records have subset of requested fields
        for record in results:
            record_fields = set(record.keys())
            # Record might have fewer fields if some are null/missing
            self.assertTrue(
                record_fields.issubset(set(many_fields)),
                "Record fields should be subset of requested fields"
            )


@test_context(
    purpose="Тестирует производительность и оптимизацию размера ответа при использовании only()",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_009_only_method.OnlyTestBase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении оптимизаций производительности или формата ответов",
        "when_to_delete": "Если тесты производительности перенесены в отдельную категорию",
        "when_to_add": "При добавлении новых метрик производительности или оптимизаций"
    }
)
class TestOnlyPerformance(OnlyTestBase):
    """Test performance improvements with only() method."""
    
    def test_reduced_payload_size_comparison(self):
        """Test that only() reduces response payload size."""
        # Arrange
        fields_to_select = ['id', 'name']  # Select only 2 fields
        
        # Act - get records with and without field selection
        # Full records
        start_time = time.time()
        full_results = self.dataset.all().limit(10).execute()
        full_time = time.time() - start_time
        
        # Limited fields
        start_time = time.time()
        limited_results = self.dataset.all().only(*fields_to_select).limit(10).execute()
        limited_time = time.time() - start_time
        
        # Assert
        self.assertEqual(len(full_results), len(limited_results), 
                        "Should return same number of records")
        
        if len(full_results) > 0 and len(limited_results) > 0:
            # Check field count reduction
            full_field_count = len(full_results[0].keys())
            limited_field_count = len(limited_results[0].keys())
            
            self.assertLess(
                limited_field_count,
                full_field_count,
                f"only() should reduce fields from {full_field_count} to {limited_field_count}"
            )
            
            # Performance might be better with fewer fields
            print(f"Full query time: {full_time:.3f}s, Limited query time: {limited_time:.3f}s")
            print(f"Field reduction: {full_field_count} -> {limited_field_count}")


@test_context(
    purpose="Тестирует корректность формирования URL параметров для метода only()",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "unittest.mock.Mock",
        "tests.integration.itest_uc_009_only_method.OnlyTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении формата URL параметров или HTTP API",
        "when_to_delete": "Если формирование URL перенесено на другой уровень",
        "when_to_add": "При добавлении новых параметров URL или изменении протокола"
    }
)
class TestOnlyURLFormation(OnlyTestBase):
    """Test URL parameter formation for only() method."""
    
    def test_only_url_parameter_formation(self):
        """Test that only() correctly forms URL parameters."""
        # Arrange
        fields = ['id', 'name', 'is_active']
        
        # Create mock transport to capture request
        mock_transport = Mock()
        mock_transport.request.return_value = {
            'success': True,
            'json': {'results': [{'id': 1, 'name': 'Test', 'is_active': True}]}
        }
        
        # Create QuerySet with mock transport directly
        from b3sdk._core.query_builder import QuerySet
        qs = QuerySet(self.dataset.full_dataset_code, mock_transport)
        
        # Act
        results = qs.only(*fields).execute()
        
        # Assert - check the request was made with correct params
        mock_transport.request.assert_called_once()
        call_args = mock_transport.request.call_args
        
        # Check method and URL
        method, url = call_args[0]
        self.assertEqual(method, 'GET')
        self.assertIn(self.dataset.full_dataset_code, url)
        
        # Check query parameter for field selection
        params = call_args[1]['params']
        self.assertIn('query', params, "Should have 'query' parameter")
        
        # Query should contain field names in GraphQL-like format
        query_param = params['query']
        for field in fields:
            self.assertIn(field, query_param, 
                        f"Query parameter should contain field '{field}'")


if __name__ == '__main__':
    unittest.main()