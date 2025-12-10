"""
Менеджер тестирования для автоматизации запуска Locust и сбора метрик.
"""
import subprocess
import os
import json
import time
import tempfile
from typing import Dict, Any, Optional


class TestManager:
    """Управление нагрузочным тестированием с помощью Locust."""
    
    def __init__(self, locustfile: str = "locustfile.py", results_dir: str = "results"):
        """
        Инициализация менеджера тестирования.
        
        Args:
            locustfile: Путь к файлу locustfile.py
            results_dir: Директория для сохранения результатов
        """
        self.locustfile = locustfile
        self.results_dir = results_dir
        os.makedirs(results_dir, exist_ok=True)
    
    def run_load_test(self, 
                     target_url: str,
                     users: int = 500,
                     spawn_rate: int = 40,
                     run_time: str = "30s",
                     output_prefix: Optional[str] = None) -> Dict[str, Any]:
        """
        Запуск нагрузочного теста в headless режиме.
        
        Args:
            target_url: URL целевой системы
            users: Количество одновременных пользователей
            spawn_rate: Скорость появления пользователей (пользователей/сек)
            run_time: Время работы теста (например, "5m", "300s")
            output_prefix: Префикс для имен файлов результатов (если None, используется timestamp)
        
        Returns:
            Словарь с информацией о запущенном тесте и путями к результатам
        """
        if output_prefix is None:
            output_prefix = f"test_{int(time.time())}"
        
        # Пути к файлам результатов
        csv_prefix = os.path.join(self.results_dir, output_prefix)
        html_report = f"{csv_prefix}_report.html"
        stats_csv = f"{csv_prefix}_stats.csv"
        failures_csv = f"{csv_prefix}_failures.csv"
        exceptions_csv = f"{csv_prefix}_exceptions.csv"
        
        # Убеждаемся, что директория существует
        os.makedirs(self.results_dir, exist_ok=True)
        
        # Команда запуска Locust
        cmd = [
            'locust',
            '-f', self.locustfile,
            '--headless',
            '--host', target_url,
            '--users', str(users),
            '--spawn-rate', str(spawn_rate),
            '--run-time', run_time,
            '--html', html_report,
            '--csv', csv_prefix,
            '--loglevel', 'INFO',
            '--only-summary'  # Показывать только итоговую статистику
        ]

        print(f"    Команда: {' '.join(cmd)}")
        
        start_time = time.time()
        print(f"    Запуск Locust... (время начала: {time.strftime('%H:%M:%S')})")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self._parse_timeout(run_time) + 120
            )
            
            elapsed_time = time.time() - start_time
            print(f"    Locust завершен за {elapsed_time:.2f} секунд")
            
            duration = time.time() - start_time
            
            # Выводим часть stdout для диагностики
            if result.stdout:
                stdout_lines = result.stdout.split('\n')
                # Выводим последние 20 строк stdout
                relevant_lines = [line for line in stdout_lines if line.strip()][-20:]
                if relevant_lines:
                    print(f"    Последние строки вывода Locust:")
                    for line in relevant_lines:
                        print(f"      {line}")
            
            # Проверяем успешность завершения
            stats_file_exists = os.path.exists(stats_csv)
            
            if result.returncode != 0 and not stats_file_exists:
                error_msg = result.stderr if result.stderr else result.stdout
                return {
                    'success': False,
                    'error': error_msg,
                    'stdout': result.stdout,
                    'stderr': result.stderr,
                    'returncode': result.returncode,
                    'duration': duration
                }
            
            # Проверяем наличие файлов результатов
            files_exist = {
                'stats_csv': os.path.exists(stats_csv),
                'html_report': os.path.exists(html_report),
                'failures_csv': os.path.exists(failures_csv) if failures_csv else False,
                'exceptions_csv': os.path.exists(exceptions_csv) if exceptions_csv else False
            }
            
            return {
                'success': True,
                'duration': duration,
                'html_report': html_report,
                'stats_csv': stats_csv,
                'failures_csv': failures_csv,
                'exceptions_csv': exceptions_csv,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'returncode': result.returncode,
                'files_exist': files_exist
            }
        
        except subprocess.TimeoutExpired:
            elapsed = time.time() - start_time
            print(f"    ⚠️  Тест превысил максимальное время выполнения (прошло {elapsed:.2f} секунд)")
            return {
                'success': False,
                'error': 'Тест превысил максимальное время выполнения',
                'duration': elapsed
            }
        except Exception as e:
            elapsed = time.time() - start_time
            print(f"    ⚠️  Исключение при выполнении теста: {e}")
            import traceback
            print(f"    Трассировка: {traceback.format_exc()[:500]}")
            return {
                'success': False,
                'error': str(e),
                'duration': elapsed
            }
    
    def _parse_timeout(self, time_str: str) -> int:
        """
        Парсинг строки времени в секунды.
        
        Args:
            time_str: Строка времени (например, "5m", "300s")
        
        Returns:
            Время в секундах
        """
        time_str = time_str.lower().strip()
        
        if time_str.endswith('s'):
            return int(time_str[:-1])
        elif time_str.endswith('m'):
            return int(time_str[:-1]) * 60
        elif time_str.endswith('h'):
            return int(time_str[:-1]) * 3600
        else:
            # Предполагаем, что это секунды
            return int(time_str)
    
    def check_locust_installed(self) -> bool:
        """
        Проверка установки Locust.
        
        Returns:
            True если Locust установлен
        """
        try:
            result = subprocess.run(['locust', '--version'], 
                                  capture_output=True, 
                                  text=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False
