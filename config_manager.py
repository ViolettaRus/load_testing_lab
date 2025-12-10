"""
Менеджер конфигураций для управления postgresql.conf и перезапуска системы.
"""
import yaml
import subprocess
import time
import requests
import os
import re
from typing import Dict, Any, Optional


class ConfigManager:
    """Управление конфигурациями PostgreSQL и перезапуск системы."""
    
    def __init__(self, compose_file: str = "docker-compose.yml", target_url: str = "http://localhost:8080", 
                 postgresql_conf: str = "postgresql.conf"):
        self.compose_file = compose_file
        self.target_url = target_url
        self.postgresql_conf = postgresql_conf
        self.compose_data = None
        self._load_compose()
    
    def _load_compose(self):
        with open(self.compose_file, 'r', encoding='utf-8') as f:
            self.compose_data = yaml.safe_load(f)
    
    def _save_compose(self):
        with open(self.compose_file, 'w', encoding='utf-8') as f:
            yaml.dump(self.compose_data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    
    def _read_postgresql_config(self) -> Dict[str, Any]:
        """Парсинг postgresql.conf и извлечение параметров."""
        config = {}
        
        if not os.path.exists(self.postgresql_conf):
            return config
        
        with open(self.postgresql_conf, 'r', encoding='utf-8') as f:
            for line in f:
                # Пропускаем комментарии и пустые строки
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                # Парсим формат: параметр = значение
                match = re.match(r'^(\w+)\s*=\s*(.+)$', line)
                if match:
                    param_name = match.group(1)
                    param_value = match.group(2).strip()
                    config[param_name] = param_value
        
        return config
    
    def _write_postgresql_config(self, config: Dict[str, Any]):
        """Запись параметров в postgresql.conf."""
        # Читаем текущий файл, чтобы сохранить комментарии и структуру
        lines = []
        if os.path.exists(self.postgresql_conf):
            with open(self.postgresql_conf, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        
        # Если файл не существует, используем шаблон
        if not lines:
            template_path = "postgres/postgresql.conf.template"
            if os.path.exists(template_path):
                with open(template_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
        
        # Обновляем значения параметров
        updated_lines = []
        updated_params = set()
        
        for line in lines:
            stripped = line.strip()
            # Если это комментарий или пустая строка, сохраняем как есть
            if not stripped or stripped.startswith('#'):
                updated_lines.append(line)
                continue
            
            # Парсим параметр
            match = re.match(r'^(\w+)\s*=\s*(.+)$', stripped)
            if match:
                param_name = match.group(1)
                if param_name in config:
                    # Обновляем значение
                    indent = len(line) - len(line.lstrip())
                    updated_lines.append(' ' * indent + f"{param_name} = {config[param_name]}\n")
                    updated_params.add(param_name)
                else:
                    # Сохраняем существующее значение
                    updated_lines.append(line)
            else:
                updated_lines.append(line)
        
        # Добавляем параметры, которых не было в файле
        for param_name, param_value in config.items():
            if param_name not in updated_params:
                updated_lines.append(f"{param_name} = {param_value}\n")
        
        # Записываем обновленный файл
        with open(self.postgresql_conf, 'w', encoding='utf-8') as f:
            f.writelines(updated_lines)
    
    def get_current_config(self) -> Dict[str, Any]:
        """Получение текущей конфигурации из postgresql.conf."""
        postgres_config = self._read_postgresql_config()
        
        config = {}
        
        # Извлекаем оптимизируемые параметры PostgreSQL с значениями по умолчанию
        config['shared_buffers'] = postgres_config.get('shared_buffers', '128MB')
        config['work_mem'] = postgres_config.get('work_mem', '4MB')
        
        # Преобразуем max_connections в число
        max_conn_str = postgres_config.get('max_connections', '100')
        try:
            config['max_connections'] = int(max_conn_str)
        except ValueError:
            config['max_connections'] = 100
        
        config['effective_cache_size'] = postgres_config.get('effective_cache_size', '256MB')
        config['maintenance_work_mem'] = postgres_config.get('maintenance_work_mem', '32MB')
        
        return config
    
    def update_postgresql_config(self, config: Dict[str, Any]):
        """Обновление конфигурации PostgreSQL в postgresql.conf."""
        postgres_config = {}
        postgres_params = ['shared_buffers', 'work_mem', 'max_connections', 
                          'effective_cache_size', 'maintenance_work_mem']
        
        for param in postgres_params:
            if param in config:
                # Преобразуем max_connections в строку для записи в файл
                if param == 'max_connections':
                    postgres_config[param] = str(config[param])
                else:
                    postgres_config[param] = config[param]
        
        if postgres_config:
            self._write_postgresql_config(postgres_config)
            # Проверяем, что файл был записан корректно
            if not os.path.exists(self.postgresql_conf):
                raise RuntimeError(f"Конфигурационный файл {self.postgresql_conf} не был создан")
    
    def restart_system(self, replicas: Optional[int] = None, reset_state: bool = True):
        compose_dir = os.path.dirname(os.path.abspath(self.compose_file))
        
        print("    Остановка системы...")
        if reset_state:
            # Сначала останавливаем контейнеры корректно
            subprocess.run(['docker', 'compose', 'stop'], 
                          cwd=compose_dir,
                          capture_output=True,
                          text=True,
                          timeout=30)
            time.sleep(2)
            # Затем удаляем контейнеры и volumes
            result = subprocess.run(['docker', 'compose', 'down', '-v'], 
                                  cwd=compose_dir,
                                  capture_output=True,
                                  text=True,
                                  timeout=60)
            if result.returncode != 0:
                print(f"    Предупреждение при остановке: {result.stderr}")
        else:
            subprocess.run(['docker', 'compose', 'down'], 
                          cwd=compose_dir,
                          capture_output=True,
                          timeout=30)
        
        time.sleep(3)
        
        print("    Запуск системы...")
        cmd = ['docker', 'compose', 'up', '-d', '--build']
        if replicas:
            cmd.extend(['--scale', f'backend={replicas}'])
        
        result = subprocess.run(cmd,
                               cwd=compose_dir,
                               capture_output=True,
                               text=True,
                               timeout=120)
        
        if result.returncode != 0:
            error_msg = result.stderr or result.stdout
            raise RuntimeError(f"Ошибка перезапуска системы: {error_msg}")
        
        time.sleep(8)
    
    def wait_for_health(self, max_wait: int = 120, check_interval: int = 5) -> bool:
        start_time = time.time()
        last_error = None
        attempt = 0
        
        while time.time() - start_time < max_wait:
            attempt += 1
            elapsed = int(time.time() - start_time)
            
            try:
                response = requests.get(f"{self.target_url}/api/health", timeout=5)
                if response.status_code == 200:
                    time.sleep(3) 
                    response2 = requests.get(f"{self.target_url}/api/posts", timeout=5)
                    if response2.status_code == 200:
                        response3 = requests.get(f"{self.target_url}/api/health", timeout=5)
                        if response3.status_code == 200:
                            return True
                    else:
                        last_error = f"/api/posts returned {response2.status_code}: {response2.text[:200]}"
                        print(f"        Ошибка: {last_error}")
                else:
                    last_error = f"/api/health returned {response.status_code}"
                    print(f"        Ошибка: {last_error}")
            except (requests.exceptions.RequestException, requests.exceptions.Timeout) as e:
                last_error = str(e)
                print(f"      Попытка {attempt}: исключение - {e}")
            
            if elapsed % 10 == 0 and elapsed > 0:  # Выводим статус каждые 10 секунд
                print(f"    Ожидание готовности системы... ({elapsed}/{max_wait}с, последняя ошибка: {last_error})")
            
            time.sleep(check_interval)
        
        print(f"    ✗ Система не готова после {max_wait} секунд. Последняя ошибка: {last_error}")
        return False
    
    def _parse_memory_value(self, value: str) -> int:
        """Парсинг значения памяти в байты для сравнения."""
        value = value.strip().upper()
        if value.endswith('KB'):
            return int(value[:-2]) * 1024
        elif value.endswith('MB'):
            return int(value[:-2]) * 1024 * 1024
        elif value.endswith('GB'):
            return int(value[:-2]) * 1024 * 1024 * 1024
        else:
            # Предполагаем байты
            return int(value)
    
    def validate_config(self, config: Dict[str, Any]) -> tuple[bool, str]:
        """Валидация параметров PostgreSQL."""
        # Валидация shared_buffers: 128MB - 512MB
        if 'shared_buffers' in config:
            value = config['shared_buffers']
            if not isinstance(value, str):
                return False, "shared_buffers должен быть строкой (например, '128MB')"
            try:
                bytes_val = self._parse_memory_value(value)
                min_bytes = self._parse_memory_value('128MB')
                max_bytes = self._parse_memory_value('512MB')
                if bytes_val < min_bytes or bytes_val > max_bytes:
                    return False, f"shared_buffers должен быть от 128MB до 512MB (текущее: {value})"
            except (ValueError, AttributeError):
                return False, f"shared_buffers имеет неверный формат: {value}"
        
        # Валидация work_mem: 4MB - 64MB
        if 'work_mem' in config:
            value = config['work_mem']
            if not isinstance(value, str):
                return False, "work_mem должен быть строкой (например, '4MB')"
            try:
                bytes_val = self._parse_memory_value(value)
                min_bytes = self._parse_memory_value('4MB')
                max_bytes = self._parse_memory_value('64MB')
                if bytes_val < min_bytes or bytes_val > max_bytes:
                    return False, f"work_mem должен быть от 4MB до 64MB (текущее: {value})"
            except (ValueError, AttributeError):
                return False, f"work_mem имеет неверный формат: {value}"
        
        # Валидация max_connections: 10 - 200
        if 'max_connections' in config:
            value = config['max_connections']
            if not isinstance(value, int):
                return False, "max_connections должен быть целым числом"
            if value < 10 or value > 200:
                return False, f"max_connections должен быть от 10 до 200 (текущее: {value})"
        
        # Валидация effective_cache_size: 256MB - 1GB
        if 'effective_cache_size' in config:
            value = config['effective_cache_size']
            if not isinstance(value, str):
                return False, "effective_cache_size должен быть строкой (например, '256MB')"
            try:
                bytes_val = self._parse_memory_value(value)
                min_bytes = self._parse_memory_value('256MB')
                max_bytes = self._parse_memory_value('1GB')
                if bytes_val < min_bytes or bytes_val > max_bytes:
                    return False, f"effective_cache_size должен быть от 256MB до 1GB (текущее: {value})"
            except (ValueError, AttributeError):
                return False, f"effective_cache_size имеет неверный формат: {value}"
        
        # Валидация maintenance_work_mem: 32MB - 128MB
        if 'maintenance_work_mem' in config:
            value = config['maintenance_work_mem']
            if not isinstance(value, str):
                return False, "maintenance_work_mem должен быть строкой (например, '32MB')"
            try:
                bytes_val = self._parse_memory_value(value)
                min_bytes = self._parse_memory_value('32MB')
                max_bytes = self._parse_memory_value('128MB')
                if bytes_val < min_bytes or bytes_val > max_bytes:
                    return False, f"maintenance_work_mem должен быть от 32MB до 128MB (текущее: {value})"
            except (ValueError, AttributeError):
                return False, f"maintenance_work_mem имеет неверный формат: {value}"
        
        return True, "OK"
