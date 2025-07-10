"""
Тесты обработки None значений в списках для __in и __not_in lookups.

Проверяет корректное преобразование None в "null" при генерации URL параметров.
"""
import unittest
from tests import test_context
from b3sdk._core.query_builder import FilterCondition


@test_context(
    purpose="Тестирует обработку None значений в списках для __in и __not_in lookups",
    covers=["b3sdk._core.query_builder.FilterCondition"],
    depends_on=[
        "b3sdk._core.query_builder.FilterCondition",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    patterns=["unit", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки None в FilterCondition или добавлении новых lookups",
        "when_to_delete": "Если отказались от поддержки None значений в списковых lookups",
        "when_to_add": "При добавлении поддержки None в других типах lookups или новых edge cases",
        "edge_cases": "Проверяет None в списках, смешанные типы, пустые списки, специальные символы"
    }
)
class TestNoneInLists(unittest.TestCase):
    """Тесты обработки None в списках для lookups."""
    
    def test_none_in_list_transforms_to_null(self):
        """None в списке должен преобразовываться в 'null'."""
        fc = FilterCondition("status", "in", [None, "active", "pending"])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "status__in")
        self.assertEqual(param_value, "null,active,pending")
    
    def test_only_none_in_list(self):
        """Список только с None значениями."""
        fc = FilterCondition("field", "in", [None])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "field__in")
        self.assertEqual(param_value, "null")
    
    def test_multiple_none_in_list(self):
        """Несколько None значений в списке."""
        fc = FilterCondition("field", "not_in", [None, "a", None, "b", None])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "field__not_in")
        self.assertEqual(param_value, "null,a,null,b,null")
    
    def test_mixed_types_with_none(self):
        """Смешанные типы с None в списке."""
        fc = FilterCondition("field", "in", [None, 1, "test", True, 3.14])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "field__in")
        self.assertEqual(param_value, "null,1,test,True,3.14")
    
    def test_none_not_in_lookup(self):
        """None в __not_in lookup."""
        fc = FilterCondition("role", "not_in", ["admin", None, "guest"])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "role__not_in")
        self.assertEqual(param_value, "admin,null,guest")
    
    def test_none_in_other_lookups(self):
        """None в других lookups (не списковых)."""
        # exact с None
        fc1 = FilterCondition("field", "exact", None)
        param_name1, param_value1 = fc1.to_param()
        
        self.assertEqual(param_name1, "field")
        self.assertIsNone(param_value1)
        
        # not с None
        fc2 = FilterCondition("field", "not", None)
        param_name2, param_value2 = fc2.to_param()
        
        self.assertEqual(param_name2, "field__not")
        self.assertIsNone(param_value2)
    
    def test_empty_list_handling(self):
        """Пустой список для __in lookup."""
        fc = FilterCondition("field", "in", [])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "field__in")
        self.assertEqual(param_value, "")
    
    def test_none_with_special_characters(self):
        """None в списке со специальными символами."""
        fc = FilterCondition("field", "in", [None, "test,value", "another;value"])
        param_name, param_value = fc.to_param()
        
        self.assertEqual(param_name, "field__in")
        # Значения со специальными символами передаются как есть
        self.assertEqual(param_value, "null,test,value,another;value")
    
    def test_integration_with_queryset(self):
        """Интеграционный тест с QuerySet."""
        from b3sdk import B3Client, F
        
        # Загружаем переменные окружения и очищаем кэш
        import os
        os.environ['B3SDK_DATASET_PATHS'] = './tests/datasets'
        
        from b3sdk._core.dataset_registry import DatasetRegistry
        DatasetRegistry.discover_datasets.cache_clear()
        
        client = B3Client("https://api.test.com", "test_token")
        dataset = client.dataset("participants")
        
        # Через kwargs
        qs1 = dataset.filter(ownership_mode__in=[None, "ООО", "ПАО"])
        params1 = qs1._build_params()
        
        self.assertEqual(params1["ownership_mode__in"], "null,ООО,ПАО")
        
        # Через F выражение
        qs2 = dataset.filter(F("ownership_mode__in") == [None, "ООО", "ПАО"])
        params2 = qs2._build_params()
        
        self.assertEqual(params2["ownership_mode__in"], "null,ООО,ПАО")
        
        # exclude с None
        qs3 = dataset.exclude(kpp__in=["123456789", None])
        params3 = qs3._build_params()
        
        self.assertEqual(params3["kpp__not_in"], "123456789,null")
    
    def test_none_boolean_confusion(self):
        """None не должен путаться с False."""
        fc1 = FilterCondition("field", "in", [None, False, True])
        _, value1 = fc1.to_param()
        
        # None -> "null", False -> "False", True -> "True"
        self.assertEqual(value1, "null,False,True")
        
        # Для isnull lookup
        fc2 = FilterCondition("field", "isnull", None)
        _, value2 = fc2.to_param()
        
        # None для isnull интерпретируется как False
        self.assertEqual(value2, "false")


if __name__ == '__main__':
    unittest.main()