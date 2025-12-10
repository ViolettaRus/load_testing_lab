#!/usr/bin/env python3
"""
Главный скрипт для автоматизированного поиска оптимальных конфигураций системы.
Оркестрирует весь процесс оптимизации: управление конфигурациями, тестирование,
оптимизацию и генерацию отчетов.
"""
import argparse
import sys
import time
import json
import requests
from pathlib import Path
from typing import Optional

from config_manager import ConfigManager
from test_manager import TestManager
from metrics_collector import MetricsCollector
from optimizer import GeneticOptimizer
from report_generator import ReportGenerator


def fitness_function_wrapper(config: dict,
                            config_manager: ConfigManager,
                            test_manager: TestManager,
                            metrics_collector: MetricsCollector,
                            target_url: str,
                            test_users: int = 50,
                            test_duration: str = "30s",
                            stabilization_delay: int = 10,
                            fixed_replicas: Optional[int] = None) -> tuple[float, dict]:
    """
    Обертка для функции приспособленности, которая интегрирует все компоненты.
    """
    try:
        config_str = ", ".join([f"{k}={v}" for k, v in sorted(config.items())])
        print(f"  Конфигурация: {config_str}")
        
        is_valid, error_msg = config_manager.validate_config(config)
        if not is_valid:
            print(f"    ОШИБКА валидации: {error_msg}")
            return 0.0, {'error': error_msg}
        
        config_manager.update_postgresql_config(config)
        
        config_manager.restart_system(replicas=fixed_replicas, reset_state=True)
        
        if not config_manager.wait_for_health(max_wait=120):
            return 0.0, {'error': 'System not ready'}
        
        if stabilization_delay > 0:
            time.sleep(stabilization_delay)
        
        api_ready = False
        last_error = None
        for attempt in range(10):
            try:
                response = requests.get(f"{target_url}/api/health", timeout=5)
                if response.status_code == 200:
                    response2 = requests.get(f"{target_url}/api/posts", timeout=5)
                    if response2.status_code == 200:
                        api_ready = True
                        print(f"      ✓ API готов к тестированию")
                        break
                    else:
                        last_error = f"/api/posts returned status {response2.status_code}: {response2.text[:200]}"
                        print(f"        Ошибка: {last_error}")
                else:
                    last_error = f"/api/health returned status {response.status_code}"
                    print(f"        Ошибка: {last_error}")
            except Exception as e:
                last_error = str(e)
                print(f"      Попытка {attempt + 1}/10: ошибка подключения - {e}")
            if attempt < 9:  # Не ждем после последней попытки
                time.sleep(3)
        
        if not api_ready:
            error_msg = f'API not ready after stabilization. Last error: {last_error}'
            print(f"    ОШИБКА: {error_msg}")
            return 0.0, {'error': error_msg}
        
        print(f"    Запуск нагрузочного теста: {test_users} пользователей, длительность {test_duration}")
        print(f"    Время начала теста: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        test_result = test_manager.run_load_test(
            target_url=target_url,
            users=test_users,
            spawn_rate=20,
            run_time=test_duration
        )
        print(f"    Время завершения теста: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if not test_result.get('success'):
            error_msg = test_result.get('error', 'Unknown error')
            returncode = test_result.get('returncode', 'unknown')
            print(f"    ОШИБКА теста: {error_msg} (код: {returncode})")
            if test_result.get('stderr'):
                print(f"    stderr: {test_result['stderr'][:500]}")
            return 0.0, {
                'error': error_msg,
                'returncode': returncode,
                'stdout': test_result.get('stdout', ''),
                'stderr': test_result.get('stderr', '')
            }
        
        metrics = metrics_collector.extract_metrics(
            test_result['stats_csv'],
            test_result.get('failures_csv')
        )
        
        if metrics['rps'] == 0.0 and test_result.get('stdout'):
            rps_from_stdout = metrics_collector.extract_rps_from_stdout(test_result['stdout'])
            if rps_from_stdout:
                metrics['rps'] = rps_from_stdout

        if metrics['rps'] == 0.0 and metrics['total_requests'] > 0:
            duration_seconds = test_result.get('duration', 300)
            metrics['rps'] = metrics_collector.calculate_rps_from_metrics(
                metrics['total_requests'],
                duration_seconds
            )

        fitness = metrics['rps']
        
        print(f"    ✓ Результат теста: RPS={fitness:.2f}, запросов={metrics['total_requests']}, ошибок={metrics['total_failures']}")
        
        tested_config_record = {
            'timestamp': time.time(),
            'config': config.copy(),
            'fitness': fitness,
            'metrics': metrics.copy()
        }
        _save_tested_config(tested_config_record)
        
        return fitness, metrics
    
    except Exception as e:
        print(e)
        return 0.0, {'error': str(e)}


def _save_tested_config(record: dict):
    """Сохранение протестированной конфигурации в файл."""
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    configs_file = results_dir / "tested_configs.json"
    
    tested_configs = []
    if configs_file.exists():
        try:
            with open(configs_file, 'r', encoding='utf-8') as f:
                tested_configs = json.load(f)
        except Exception as e:
            print(f"    Предупреждение: не удалось прочитать существующий файл конфигураций: {e}")
            tested_configs = []
    
    tested_configs.append(record)
    
    try:
        with open(configs_file, 'w', encoding='utf-8') as f:
            json.dump(tested_configs, f, indent=2, ensure_ascii=False)
        print(f"    Конфигурация сохранена в {configs_file} (всего записей: {len(tested_configs)})")
    except Exception as e:
        print(f"    ОШИБКА сохранения конфигурации: {e}")


def main():
    """Главная функция."""
    parser = argparse.ArgumentParser(
        description='Автоматизированный поиск оптимальных конфигураций системы'
    )
    parser.add_argument('--target-url', type=str, default='http://localhost:8080',
                       help='URL целевой системы (по умолчанию: http://localhost:8080)')
    parser.add_argument('--generations', type=int, default=5,
                       help='Количество поколений (по умолчанию: 5)')
    parser.add_argument('--population-size', type=int, default=6,
                       help='Размер популяции (по умолчанию: 6)')
    parser.add_argument('--test-users', type=int, default=50,
                       help='Количество пользователей для теста (по умолчанию: 50)')
    parser.add_argument('--test-duration', type=str, default='1m',
                       help='Длительность теста (по умолчанию: 1m)')
    parser.add_argument('--stabilization-delay', type=int, default=10,
                       help='Задержка после готовности системы перед запуском теста (сек)')
    parser.add_argument('--compose-file', type=str, default='docker-compose.yml',
                       help='Путь к docker-compose.yml (по умолчанию: docker-compose.yml)')
    
    args = parser.parse_args()
    
    print("Автоматизированный поиск оптимальных конфигураций")
    print(f"Поколений: {args.generations}, Популяция: {args.population_size}, Тест: {args.test_users} пользователей, {args.test_duration}")
    
    config_manager = ConfigManager(
        compose_file=args.compose_file,
        target_url=args.target_url
    )
    test_manager = TestManager()
    metrics_collector = MetricsCollector()
    report_generator = ReportGenerator()

    if not test_manager.check_locust_installed():
        print("ОШИБКА: Locust не установлен!")
        sys.exit(1)

    initial_config = config_manager.get_current_config()
    
    # Используем значение по умолчанию или можно добавить параметр командной строки
    fixed_replicas = 2
    initial_fitness, initial_metrics = fitness_function_wrapper(
        initial_config, config_manager, test_manager, metrics_collector,
        args.target_url, args.test_users, args.test_duration,
        stabilization_delay=args.stabilization_delay,
        fixed_replicas=fixed_replicas
    )
    initial_rps = initial_fitness
    
    print(f"Начальный RPS: {initial_rps:.2f}")

    param_ranges = {
        'shared_buffers': ('128MB', '512MB'),
        'work_mem': ('4MB', '64MB'),
        'max_connections': (50, 200),
        'effective_cache_size': ('256MB', '1GB'),
        'maintenance_work_mem': ('32MB', '128MB')
    }
    
    def fitness_function(config: dict) -> tuple[float, dict]:
        return fitness_function_wrapper(
            config, config_manager, test_manager, metrics_collector,
            args.target_url, args.test_users, args.test_duration,
            stabilization_delay=args.stabilization_delay,
            fixed_replicas=fixed_replicas
        )
    
    optimizer = GeneticOptimizer(
        fitness_function=fitness_function,
        param_ranges=param_ranges,
        population_size=args.population_size,
        crossover_prob=0.7,
        mutation_prob=0.2,
        elite_size=2,
        tournament_size=3,
        initial_config=initial_config
    )
    
    # Запуск оптимизации
    best_individual = optimizer.run(
        max_generations=args.generations,
        convergence_threshold=0.01
    )
    
    print(f"\nОптимизация завершена. Лучший RPS: {best_individual.fitness:.2f}")
    
    history_file = Path("results") / f"optimization_history_{int(time.time())}.json"
    history_file.parent.mkdir(exist_ok=True)
    optimizer.save_history(str(history_file))

    best_config_file = Path("configs") / "best_config.json"
    best_config_file.parent.mkdir(exist_ok=True)
    with open(best_config_file, 'w', encoding='utf-8') as f:
        json.dump(best_individual.genes, f, indent=2, ensure_ascii=False)
    
    report_path = report_generator.generate_report(
        optimization_history=optimizer.history,
        best_config=best_individual.genes,
        initial_config=initial_config,
        initial_rps=initial_rps
    )

    improvement = ((best_individual.fitness - initial_rps) / initial_rps * 100) if initial_rps > 0 else 0
    print(f"Начальный RPS: {initial_rps:.2f}, Оптимальный RPS: {best_individual.fitness:.2f}, Прирост: {improvement:+.2f}%")
    print(f"Отчет: {report_path}")
    
    config_manager.update_postgresql_config(initial_config)
    config_manager.restart_system(replicas=fixed_replicas, reset_state=True)


if __name__ == '__main__':
    main()
