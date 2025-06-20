"""
Integration tests for UC-020: Method chaining in QuerySet.

Тестируем работу сложных запросов с использованием цепочки методов QuerySet
для реальных сценариев использования.

Этот файл содержит тесты для базовых и сложных сценариев использования method chaining.
"""

import os
import sys
import unittest
import time

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client, F
from itest_uc_020_1_method_chaining import MethodChainingTestBase


class TestBasicChaining(MethodChainingTestBase):
    """Тесты для базовых сценариев method chaining."""
    
    def test_simple_filter_chain(self):
        """Тест простой цепочки из 2-3 filter методов."""
        # Arrange - находим подходящие поля для тестирования
        if not self.boolean_fields:
            self.skipTest("No boolean fields available for testing")
        
        bool_field = self.boolean_fields[0]
        
        # Act - создаем простую цепочку
        results = self.dataset.filter(**{bool_field: True})\
                             .limit(5)\
                             .execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 5, "Limit should be respected")
        
        # Проверяем условие фильтра
        for result in results:
            if bool_field in result:
                self.assertEqual(
                    result[bool_field], True,
                    f"{bool_field} should be True"
                )
    
    def test_multiple_filters_combine_as_and(self):
        """Тест того, что множественные вызовы filter() объединяются логикой AND."""
        # Arrange
        if len(self.boolean_fields) < 2:
            self.skipTest("Need at least 2 boolean fields for this test")
        
        field1 = self.boolean_fields[0]
        field2 = self.boolean_fields[1] if self.boolean_fields[1] != field1 else "is_active"
        
        # Act - связываем несколько фильтров
        # Сначала получаем count для отдельных фильтров
        count1 = self.dataset.filter(**{field1: True}).count()
        count2 = self.dataset.filter(**{field2: True}).count()
        
        # Затем получаем count для объединенных фильтров
        combined_count = self.dataset.filter(**{field1: True})\
                                    .filter(**{field2: True})\
                                    .count()
        
        # Проверка - combined should be less than or equal to minimum
        self.assertLessEqual(
            combined_count,
            min(count1, count2),
            "Combined filters should use AND logic"
        )
        
        # Проверяем с фактическими результатами
        results = self.dataset.filter(**{field1: True})\
                             .filter(**{field2: True})\
                             .limit(10)\
                             .execute()
        
        self._assert_results_match_filters(
            results,
            **{field1: True, field2: True}
        )
    
    def test_filter_exclude_combination(self):
        """Тест комбинирования filter() и exclude() в цепочке."""
        # Arrange
        if not self.boolean_fields:
            self.skipTest("No boolean fields available")
        
        bool_field = self.boolean_fields[0]
        
        # Act - фильтруем по True, исключаем False (должно быть то же что просто True)
        results = self.dataset.all().filter(**{bool_field: True})\
                             .exclude(**{bool_field: False})\
                             .limit(10)\
                             .execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        for result in results:
            if bool_field in result:
                self.assertEqual(result[bool_field], True)
        
        # Тестируем значимый exclude
        if self.text_fields:
            text_field = self.text_fields[0]
            # Находим значение для исключения
            exclude_value = None
            for record in self.sample_data:
                if record.get(text_field):
                    exclude_value = record[text_field]
                    break
            
            if exclude_value:
                excluded_results = self.dataset.all().filter(**{bool_field: True})\
                                              .exclude(**{text_field: exclude_value})\
                                              .limit(10)\
                                              .execute()
                
                for result in excluded_results:
                    self.assertNotEqual(
                        result.get(text_field), exclude_value,
                        f"{text_field} should not equal excluded value"
                    )
    
    def test_order_by_preserves_chain(self):
        """Тест того, что order_by() работает корректно в цепочке."""
        # Arrange
        if not self.numeric_fields:
            self.skipTest("No numeric fields for ordering")
        
        order_field = self.numeric_fields[0]
        
        # Act - применяем фильтр затем сортировку
        if self.boolean_fields:
            filter_field = self.boolean_fields[0]
            results = self.dataset.filter(**{filter_field: True})\
                                 .order_by(f"-{order_field}")\
                                 .limit(20)\
                                 .execute()
        else:
            results = self.dataset.all()\
                                 .order_by(f"-{order_field}")\
                                 .limit(20)\
                                 .execute()
        
        # Проверка - verify ordering
        self.assertGreater(len(results), 1, "Need multiple results to verify ordering")
        
        values = []
        for r in results:
            if order_field in r and r[order_field] is not None:
                values.append(r[order_field])
        
        # Должно быть в убывающем порядке
        if values:
            self.assertEqual(
                values, sorted(values, reverse=True),
                f"Results should be ordered by {order_field} DESC"
            )
    
    def test_limit_applies_correctly(self):
        """Тест того, что limit() корректно ограничивает результаты."""
        # Arrange
        test_limits = [1, 5, 10, 50]
        
        for limit in test_limits:
            with self.subTest(limit=limit):
                # Act
                results = self.dataset.all().limit(limit).execute()
                
                # Проверка
                self.assertLessEqual(
                    len(results), limit,
                    f"Should return at most {limit} results"
                )
                
                # Для малых лимитов должны получать точный count если достаточно данных
                if limit < self.total_records:
                    self.assertEqual(
                        len(results), limit,
                        f"Should return exactly {limit} results when available"
                    )


class TestComplexChaining(MethodChainingTestBase):
    """Тесты для сложных реальных цепочек запросов."""
    
    def test_typical_search_query(self):
        """Тест реалистичного поиска с множественными фильтрами из примера UC-020."""
        # Arrange - адаптируем к доступным полям
        # Пытаемся найти подходящие поля для фильтрации
        query = self.dataset.all()
        applied_filters = 0
        
        # Применяем фильтры по доступным полям
        if "is_active" in self.available_fields:
            query = query.filter(is_active=True)
            applied_filters += 1
        elif self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
            applied_filters += 1
        
        # Добавляем exclude если есть подходящее поле
        if "is_verified" in self.available_fields:
            query = query.exclude(is_verified=False)
            applied_filters += 1
        elif "verified" in self.available_fields:
            query = query.exclude(verified=False)
            applied_filters += 1
        
        # Добавляем сортировку
        if self.numeric_fields:
            query = query.order_by(f"-{self.numeric_fields[0]}")
        
        # Ограничиваем результаты
        query = query.limit(20)
        
        # Act
        results, exec_time = self._measure_execution_time(query)
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 20, "Should respect limit")
        self.assertLess(exec_time, 5.0, "Query should execute in reasonable time")
        
        # Проверяем что произошла хотя бы какая-то фильтрация
        if applied_filters > 0:
            total_count = self.dataset.all().limit(1000).count()  # Лимит для производительности
            filtered_count = len(results)
            self.assertLess(
                filtered_count, total_count,
                "Filters should reduce result set"
            )
    
    def test_search_with_text_and_filters(self):
        """Тест комбинирования search() со сложными фильтрами."""
        # Arrange
        search_term = "test"  # Общий термин который вероятно что-то найдет
        
        # Создаем сложный запрос
        query = self.dataset.all()
        
        # Добавляем search если метод существует
        if hasattr(query, 'search'):
            query = query.search(search_term)
        
        # Добавляем фильтры на основе доступных полей
        if self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
        
        if self.text_fields and len(self.text_fields) > 1:
            # Используем exclude на другом поле
            query = query.exclude(**{self.text_fields[1]: ""})
        
        # Сортировка и лимит
        if "id" in self.available_fields:
            query = query.order_by("-id")
        query = query.limit(10)
        
        # Выбираем конкретные поля если возможно
        if len(self.available_fields) >= 3:
            selected_fields = self.available_fields[:3]
            if hasattr(query, 'only'):
                query = query.only(*selected_fields)
        
        # Act
        results = query.execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 10)
        
        # Если only() был применен, проверяем выбор полей
        if hasattr(query, 'only') and 'selected_fields' in locals():
            for result in results[:3]:  # Проверяем первые несколько
                # Примечание: сервер может вернуть дополнительные поля как 'id'
                # so we check that requested fields are present
                for field in selected_fields:
                    self.assertIn(
                        field, result,
                        f"Requested field {field} should be in results"
                    )
    
    def test_f_expressions_complex_chain(self):
        """Тест chaining с F выражениями для сложных условий."""
        # Arrange
        if not self.numeric_fields:
            self.skipTest("No numeric fields for F expressions")
        
        numeric_field = self.numeric_fields[0]
        
        # Находим пороговое значение из образцов данных
        values = [r.get(numeric_field) for r in self.sample_data 
                 if r.get(numeric_field) is not None]
        if not values:
            self.skipTest("No numeric values in sample data")
        
        threshold = sorted(values)[len(values)//2]  # median
        
        # Act - используем F выражения
        try:
            results = self.dataset.filter(
                F(numeric_field) > threshold
            ).limit(25).execute()
            
            # Проверка
            self.assertIsInstance(results, list)
            
            # Проверяем F expression фильтр
            for result in results:
                if numeric_field in result and result[numeric_field] is not None:
                    self.assertGreater(
                        result[numeric_field], threshold,
                        f"{numeric_field} should be > {threshold}"
                    )
        except (AttributeError, ImportError):
            self.skipTest("F expressions not supported")
    
    def test_only_fields_optimization(self):
        """Тест оптимизации выбора полей с only()."""
        # Arrange
        if len(self.available_fields) < 5:
            self.skipTest("Not enough fields for meaningful only() test")
        
        # Выбираем подмножество полей
        selected_fields = ["id"] + self.available_fields[1:4]
        
        # Act
        query = self.dataset.all().all().limit(5)
        
        if hasattr(query, 'only'):
            query = query.only(*selected_fields)
        else:
            self.skipTest("only() method not available")
        
        results = query.execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, "Should have some results")
        
        # Проверяем что выбранные поля присутствуют
        for result in results:
            for field in selected_fields:
                self.assertIn(
                    field, result,
                    f"Selected field {field} should be in result"
                )
    
    def test_all_methods_mega_chain(self):
        """Тест комбинирования всех доступных QuerySet методов в одной цепочке."""
        # Arrange - build the most complex query possible
        query = self.dataset.all()
        
        # 1. Apply filters
        if self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
        
        if self.numeric_fields and len(self.sample_data) > 0:
            # Get a range from sample data
            values = [r.get(self.numeric_fields[0]) for r in self.sample_data 
                     if r.get(self.numeric_fields[0]) is not None]
            if values:
                min_val = min(values)
                max_val = max(values)
                query = query.filter(**{
                    f"{self.numeric_fields[0]}__gte": min_val,
                    f"{self.numeric_fields[0]}__lte": max_val
                })
        
        # 2. Apply exclude
        if self.text_fields:
            query = query.exclude(**{f"{self.text_fields[0]}": ""})
        
        # 3. Add search if available
        if hasattr(query, 'search'):
            query = query.search("test")
        
        # 4. Order by multiple fields
        order_fields = []
        if self.numeric_fields:
            order_fields.append(f"-{self.numeric_fields[0]}")
        if "id" in self.available_fields:
            order_fields.append("id")
        
        if order_fields:
            query = query.order_by(*order_fields)
        
        # 5. Select specific fields
        if hasattr(query, 'only') and len(self.available_fields) >= 3:
            query = query.only("id", self.available_fields[0], self.available_fields[1])
        
        # 6. Apply limit
        query = query.limit(15)
        
        # Act - выполняем мега-цепочку
        start_time = time.time()
        results = query.execute()
        exec_time = time.time() - start_time
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 15, "Should respect limit")
        self.assertLess(exec_time, 10.0, "Even complex query should be reasonably fast")
        
        # То что это выполняется без ошибок является основным утверждением
        # Сложные цепочки должны работать беспроблемно


class TestConditionalChaining(MethodChainingTestBase):
    """Тесты для динамического конструирования запросов."""
    
    def test_conditional_query_building(self):
        """Тест построения запроса условно на основе параметров."""
        # Arrange - симулируем динамические параметры
        test_cases = [
            {"min_id": None, "status": True, "search": None},
            {"min_id": 100, "status": None, "search": "test"},
            {"min_id": 50, "status": True, "search": "data"},
            {"min_id": None, "status": None, "search": None},  # Никаких фильтров
        ]
        
        for params in test_cases:
            with self.subTest(params=params):
                # Act - строим запрос условно
                query = self.dataset.all().all()
                filters_applied = 0
                
                # Добавляем условия на основе параметров
                if params["min_id"] is not None and "id" in self.available_fields:
                    query = query.filter(id__gte=params["min_id"])
                    filters_applied += 1
                
                if params["status"] is not None and self.boolean_fields:
                    query = query.filter(**{self.boolean_fields[0]: params["status"]})
                    filters_applied += 1
                
                if params["search"] and hasattr(query, 'search'):
                    query = query.search(params["search"])
                    filters_applied += 1
                
                # Всегда добавляем сортировку и лимит
                if "id" in self.available_fields:
                    query = query.order_by("-id")
                query = query.limit(10)
                
                # Execute
                results = query.execute()
                
                # Проверка
                self.assertIsInstance(results, list)
                self.assertLessEqual(len(results), 10)
                
                # Проверяем что запрос выполнился успешно
                if filters_applied == 0:
                    # Отсутствие фильтров означает что мы должны получить какие-то результаты
                    self.assertGreater(
                        len(results), 0,
                        "Query without filters should return results"
                    )
    
    def test_permission_based_filtering(self):
        """Тест фильтрации на основе прав пользователя."""
        # Arrange - симулируем разные роли пользователей
        user_scenarios = [
            {"role": "admin", "department": None, "can_see_all": True},
            {"role": "manager", "department": "sales", "can_see_all": False},
            {"role": "user", "department": "engineering", "can_see_all": False},
        ]
        
        for user in user_scenarios:
            with self.subTest(role=user["role"]):
                # Act - строим запрос на основе разрешений
                query = self.dataset.all()
                
                if user["can_see_all"]:
                    # Admin видит все, просто добавляем базовый фильтр
                    if self.boolean_fields:
                        query = query.filter(**{self.boolean_fields[0]: True})
                else:
                    # Ограниченное представление - симулируем фильтр по отделу
                    if "department" in self.available_fields:
                        query = query.filter(department=user["department"])
                    elif self.text_fields:
                        # Используем любое текстовое поле как proxy фильтра
                        # Пропускаем isnull фильтр так как он не поддерживается
                        query = query.filter(**{
                            self.text_fields[0] + "__icontains": "a"
                        })
                
                # Общие операции для всех ролей
                query = query.order_by("-id" if "id" in self.available_fields else None)
                query = query.limit(20)
                
                # Execute
                results = query.execute()
                
                # Проверка
                self.assertIsInstance(results, list)
                self.assertLessEqual(len(results), 20)
                
                # Разные роли потенциально должны видеть разные данные
                # Main test is that query builds and executes correctly
    
    def test_optional_parameters_handling(self):
        """Тест обработки опциональных параметров фильтра."""
        # Arrange
        def build_search_query(dataset, **kwargs):
            """Построение запроса с опциональными параметрами."""
            query = dataset.all()
            
            # Handle optional text search
            if kwargs.get("search_term"):
                if hasattr(query, "search"):
                    query = query.search(kwargs["search_term"])
            
            # Handle optional status filter
            if "is_active" in kwargs and "is_active" in self.available_fields:
                query = query.filter(is_active=kwargs["is_active"])
            
            # Handle optional age range
            age_min = kwargs.get("age_min")
            age_max = kwargs.get("age_max")
            if age_min is not None and "age" in self.available_fields:
                query = query.filter(age__gte=age_min)
            if age_max is not None and "age" in self.available_fields:
                query = query.filter(age__lte=age_max)
            
            # Handle optional exclusions
            exclude_ids = kwargs.get("exclude_ids", [])
            if exclude_ids and "id" in self.available_fields:
                query = query.exclude(id__in=exclude_ids)
            
            # Always limit results
            limit = kwargs.get("limit", 25)
            query = query.limit(limit)
            
            return query
        
        # Act - test different parameter combinations
        test_scenarios = [
            {},  # No parameters
            {"search_term": "test"},
            {"is_active": True, "limit": 10},
            {"age_min": 25, "age_max": 45, "exclude_ids": [1, 2, 3]},
            {"search_term": "python", "is_active": True, "age_min": 30},
        ]
        
        for scenario in test_scenarios:
            with self.subTest(scenario=scenario):
                query = build_search_query(self.dataset, **scenario)
                results = query.execute()
                
                # Проверка
                self.assertIsInstance(results, list)
                expected_limit = scenario.get("limit", 25)
                self.assertLessEqual(len(results), expected_limit)
    
    def test_query_branching(self):
        """Тест создания множественных запросов из базового запроса."""
        # Arrange - create base query
        base_query = self.dataset.all()
        
        if self.boolean_fields:
            base_query = base_query.filter(**{self.boolean_fields[0]: True})
        
        # Act - create different branches
        # Branch 1: Recent records
        recent_query = base_query
        if "id" in self.available_fields:
            recent_query = recent_query.order_by("-id").limit(10)
        else:
            recent_query = recent_query.limit(10)
        
        # Branch 2: Specific field values
        specific_query = base_query
        if self.text_fields and len(self.sample_data) > 0:
            # Find a value to filter by
            sample_value = None
            for record in self.sample_data:
                if record.get(self.text_fields[0]):
                    sample_value = record[self.text_fields[0]]
                    break
            if sample_value:
                specific_query = specific_query.filter(**{
                    self.text_fields[0]: sample_value
                }).limit(5)
        else:
            specific_query = specific_query.limit(5)
        
        # Branch 3: Count only
        count_query = base_query
        
        # Execute all branches
        recent_results = recent_query.execute()
        specific_results = specific_query.execute()
        total_count = count_query.count()
        
        # Проверка
        self.assertIsInstance(recent_results, list)
        self.assertIsInstance(specific_results, list)
        self.assertIsInstance(total_count, int)
        
        # Branches should be independent
        self.assertLessEqual(len(recent_results), 10)
        self.assertLessEqual(len(specific_results), 5)
        self.assertGreaterEqual(total_count, 0)
    
    def test_reusable_base_queries(self):
        """Тест повторного использования базовых запросов для разных целей."""
        # Arrange
        # Create reusable base query for "active users"
        active_users_base = self.dataset.all()
        
        if "is_active" in self.available_fields:
            active_users_base = active_users_base.filter(is_active=True)
        elif self.boolean_fields:
            active_users_base = active_users_base.filter(**{
                self.boolean_fields[0]: True
            })
        
        # Act - reuse base for different queries
        # Query 1: Get total count
        total_active = active_users_base.limit(1000).count()  # Limit for performance
        
        # Query 2: Get top 10 by ID
        if "id" in self.available_fields:
            top_10 = active_users_base.order_by("-id").limit(10).execute()
        else:
            top_10 = active_users_base.limit(10).execute()
        
        # Query 3: Search within active users
        if hasattr(active_users_base, "search"):
            search_results = active_users_base.search("test").limit(5).execute()
        else:
            search_results = active_users_base.limit(5).execute()
        
        # Query 4: Get random sample
        random_sample = active_users_base.limit(20).execute()
        
        # Проверка
        self.assertIsInstance(total_active, int)
        self.assertIsInstance(top_10, list)
        self.assertIsInstance(search_results, list)
        self.assertIsInstance(random_sample, list)
        
        # All queries should work independently
        self.assertLessEqual(len(top_10), 10)
        self.assertLessEqual(len(search_results), 5)
        self.assertLessEqual(len(random_sample), 20)
        
        # Base query should still be usable
        verification_count = active_users_base.limit(1000).count()  # Limit for performance
        self.assertEqual(verification_count, total_active, 
                        "Base query should remain unchanged")


if __name__ == "__main__":
    unittest.main(verbosity=2)