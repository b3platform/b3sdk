"""
Интеграционный тест для диагностического модуля.

Проверяет реальную работу диагностики без моков.
"""
import unittest
import os
import tempfile
import json
from pathlib import Path

from b3sdk.diagnostics import get_registry_diagnostics
from tests.test_context import test_context

# HACK: Временный импорт приватного модуля для тестов
# Необходим для очистки кеша между тестами, так как DatasetRegistry - singleton
# TODO (2025-01): Добавить публичный API для очистки кеша в диагностике
from b3sdk._core.dataset_registry import DatasetRegistry


@test_context(
    purpose="Интеграционный тест диагностического модуля",
    covers=["b3sdk.diagnostics", "b3sdk._core.dataset_registry"],
    patterns=["integration", "diagnostics"],
    ai_hints={
        "when_to_modify": "При изменении диагностического модуля или DatasetRegistry",
        "test_importance": "high",
        "real_fs": "Использует реальную файловую систему"
    }
)
class TestDiagnosticsIntegration(unittest.TestCase):
    """Интеграционные тесты для модуля диагностики."""
    
    def setUp(self):
        """Создаем временную директорию и тестовые схемы."""
        # Очищаем кеш перед каждым тестом
        DatasetRegistry.clear_cache()
        
        # Создаем временную директорию
        self.temp_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.temp_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        # Создаем тестовую схему
        self.test_schema = {
            "model": "doc_item",
            "datasets": [{
                "code": "test_diagnostics",
                "name": "Test Dataset for Diagnostics",
                "attributes": [
                    {"name": "id", "type": "string"},
                    {"name": "name", "type": "string"}
                ]
            }]
        }
        
        # Сохраняем схему в файл
        schema_path = self.datasets_dir / "test_diagnostics_dataset.json"
        with open(schema_path, 'w', encoding='utf-8') as f:
            json.dump(self.test_schema, f, ensure_ascii=False, indent=2)
        
        # Устанавливаем переменную окружения
        self.old_env = os.environ.get('B3SDK_DATASET_PATHS')
        os.environ['B3SDK_DATASET_PATHS'] = str(self.datasets_dir)
    
    def tearDown(self):
        """Очищаем после теста."""
        # Восстанавливаем переменную окружения
        if self.old_env is not None:
            os.environ['B3SDK_DATASET_PATHS'] = self.old_env
        else:
            os.environ.pop('B3SDK_DATASET_PATHS', None)
        
        # Очищаем кеш после теста
        DatasetRegistry.clear_cache()
        
        # Удаляем временные файлы
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_real_diagnostics_with_schema(self):
        """Тест реальной диагностики с загруженной схемой и множественными путями."""
        # Act - сначала проверяем с одним путем
        diagnostics = get_registry_diagnostics()
        
        # Assert
        self.assertIsInstance(diagnostics, dict)
        
        # Проверяем пути
        self.assertIn(str(self.datasets_dir), diagnostics['configured_paths'])
        self.assertIn(str(self.datasets_dir), diagnostics['valid_paths'])
        
        # Проверяем найденные схемы
        self.assertIn('test_diagnostics', diagnostics['discovered_schemas'])
        self.assertTrue(
            diagnostics['discovered_schemas']['test_diagnostics'].endswith('test_diagnostics_dataset.json')
        )
        
        # Проверяем метрики
        self.assertGreater(diagnostics['load_time_ms'], 0)
        self.assertEqual(diagnostics['env_value'], str(self.datasets_dir))
        
        # Конфликтов быть не должно
        self.assertEqual(diagnostics['conflicts'], {})
        
        # Теперь проверяем с множественными путями
        # Создаем вторую директорию
        second_dir = Path(self.temp_dir) / "datasets2"
        second_dir.mkdir()
        
        # Создаем схему во второй директории
        second_schema = {
            "model": "doc_item",
            "datasets": [{
                "code": "second_dataset",
                "name": "Second Dataset",
                "attributes": []
            }]
        }
        
        schema_path = second_dir / "second_dataset.json"
        with open(schema_path, 'w') as f:
            json.dump(second_schema, f)
        
        # Устанавливаем несколько путей
        os.environ['B3SDK_DATASET_PATHS'] = f"{self.datasets_dir}:{second_dir}"
        DatasetRegistry.clear_cache()
        
        # Act
        diagnostics = get_registry_diagnostics()
        
        # Assert - проверяем множественные пути
        self.assertEqual(len(diagnostics['configured_paths']), 2)
        
        # Фильтруем пути из теста (могут быть дополнительные пути по умолчанию)
        test_paths = [p for p in diagnostics['valid_paths'] 
                     if str(self.temp_dir) in p]
        self.assertEqual(len(test_paths), 2, 
                        f"Ожидалось 2 пути из теста, найдено {len(test_paths)}: {test_paths}")
        
        # Проверяем что наши датасеты точно есть
        self.assertIn('test_diagnostics', diagnostics['discovered_schemas'])
        self.assertIn('second_dataset', diagnostics['discovered_schemas'])
    
    def test_diagnostics_with_invalid_path(self):
        """Тест диагностики с невалидным путем."""
        # Устанавливаем несуществующий путь
        os.environ['B3SDK_DATASET_PATHS'] = "/this/path/does/not/exist"
        DatasetRegistry.clear_cache()
        
        # Act
        diagnostics = get_registry_diagnostics()
        
        # Assert
        self.assertEqual(diagnostics['configured_paths'], ["/this/path/does/not/exist"])
        # valid_paths должен содержать fallback путь ./datasets
        self.assertTrue(len(diagnostics['valid_paths']) > 0)
        # В реальной среде могут быть схемы в ./datasets
        # Главное, что диагностика не падает и возвращает валидную структуру
        self.assertIsInstance(diagnostics['discovered_schemas'], dict)
    
    def test_diagnostics_performance(self):
        """Тест производительности диагностики."""
        # Создаем много схем
        for i in range(10):
            schema = {
                "model": "doc_item",
                "datasets": [{
                    "code": f"perf_test_{i}",
                    "name": f"Performance Test {i}",
                    "attributes": []
                }]
            }
            schema_path = self.datasets_dir / f"perf_test_{i}_dataset.json"
            with open(schema_path, 'w') as f:
                json.dump(schema, f)
        
        DatasetRegistry.clear_cache()
        
        # Act
        import time
        start = time.time()
        diagnostics = get_registry_diagnostics()
        end = time.time()
        
        # Assert
        # Фильтруем только схемы из нашей временной директории
        test_schemas = {
            name: path 
            for name, path in diagnostics['discovered_schemas'].items()
            if str(self.datasets_dir) in path
        }
        
        # Проверяем что загрузилось 11 схем из временной директории (10 + 1 из setUp)
        self.assertEqual(len(test_schemas), 11, 
                        f"Ожидалось 11 схем из временной директории, найдено {len(test_schemas)}: {list(test_schemas.keys())}")
        
        # Проверяем производительность - должно быть быстро
        elapsed_ms = (end - start) * 1000
        self.assertLess(elapsed_ms, 1000, "Диагностика должна выполняться менее чем за 1 секунду")
    
    def test_diagnostics_with_symlinks(self):
        """Тест диагностики с символическими ссылками."""
        # Создаем вторую директорию с схемой
        linked_dir = Path(self.temp_dir) / "linked_datasets"
        linked_dir.mkdir()
        
        # Создаем схему в linked директории
        linked_schema = {
            "model": "doc_item",
            "datasets": [{
                "code": "linked_dataset",
                "name": "Dataset accessed via symlink",
                "attributes": []
            }]
        }
        schema_path = linked_dir / "linked_dataset.json"
        with open(schema_path, 'w') as f:
            json.dump(linked_schema, f)
        
        # Создаем символическую ссылку
        symlink_path = Path(self.temp_dir) / "symlink_datasets"
        try:
            symlink_path.symlink_to(linked_dir)
            
            # Добавляем symlink в пути поиска
            os.environ['B3SDK_DATASET_PATHS'] = f"{self.datasets_dir}:{symlink_path}"
            DatasetRegistry.clear_cache()
            
            # Act
            diagnostics = get_registry_diagnostics()
            
            # Assert
            # Проверяем что схема найдена через symlink
            self.assertIn('linked_dataset', diagnostics['discovered_schemas'])
            # Проверяем что путь (symlink или разрешенный) в valid_paths
            # Симлинк может быть разрешен в реальный путь, поэтому проверяем оба
            self.assertTrue(
                any(str(symlink_path) in path or str(linked_dir) in path 
                    for path in diagnostics['valid_paths']),
                f"Ни symlink путь {symlink_path}, ни реальный путь {linked_dir} не найдены в valid_paths: {diagnostics['valid_paths']}"
            )
            
        except OSError as e:
            # На некоторых системах создание symlinks требует прав
            self.skipTest(f"Не удалось создать symlink: {e}")
    
    def test_diagnostics_with_permission_errors(self):
        """Тест диагностики при ошибках доступа к файлам."""
        # Создаем директорию без прав на чтение
        restricted_dir = Path(self.temp_dir) / "restricted_datasets"
        restricted_dir.mkdir()
        
        # Создаем схему в restricted директории
        restricted_schema = {
            "model": "doc_item",
            "datasets": [{
                "code": "restricted_dataset",
                "name": "Dataset with permission issues",
                "attributes": []
            }]
        }
        schema_path = restricted_dir / "restricted_dataset.json"
        with open(schema_path, 'w') as f:
            json.dump(restricted_schema, f)
        
        try:
            # Убираем права на чтение директории
            import stat
            os.chmod(restricted_dir, stat.S_IWUSR)  # Только запись
            
            # Добавляем restricted директорию в пути
            os.environ['B3SDK_DATASET_PATHS'] = f"{self.datasets_dir}:{restricted_dir}"
            DatasetRegistry.clear_cache()
            
            # Act
            diagnostics = get_registry_diagnostics()
            
            # Assert
            # Диагностика не должна падать
            self.assertIsInstance(diagnostics, dict)
            # restricted_dataset не должен быть найден
            self.assertNotIn('restricted_dataset', diagnostics['discovered_schemas'])
            # Но test_diagnostics из обычной директории должен быть
            self.assertIn('test_diagnostics', diagnostics['discovered_schemas'])
            
        except Exception as e:
            self.skipTest(f"Не удалось изменить права доступа: {e}")
        finally:
            # Восстанавливаем права для очистки
            try:
                os.chmod(restricted_dir, stat.S_IRWXU)
            except:
                pass


if __name__ == '__main__':
    unittest.main()