"""
Сборщик метрик для извлечения RPS и других метрик из результатов Locust.
"""
import csv
import json
import re
from typing import Dict, Any, Optional, List
from pathlib import Path


class MetricsCollector:
    """Извлечение метрик из результатов нагрузочного тестирования Locust."""
    
    def __init__(self):
        """Инициализация сборщика метрик."""
        pass
    
    def extract_metrics(self, stats_csv_path: str, failures_csv_path: Optional[str] = None) -> Dict[str, Any]:
        metrics = {
            'rps': 0.0,
            'total_requests': 0,
            'total_failures': 0,
            'failure_rate': 0.0,
            'avg_response_time': 0.0,
            'median_response_time': 0.0,
            'p95_response_time': 0.0,
            'p99_response_time': 0.0,
            'min_response_time': 0.0,
            'max_response_time': 0.0,
            'valid': False
        }
        
        if not Path(stats_csv_path).exists():
            return metrics
        
        try:
            with open(stats_csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get('Type') in ['Aggregated', 'Total'] or 'Aggregated' in row.get('Name', ''):
                        metrics['total_requests'] = int(row.get('Request Count', 0))
                        metrics['total_failures'] = int(row.get('Failure Count', 0))

                        if metrics['total_requests'] > 0:
                            metrics['failure_rate'] = (metrics['total_failures'] / metrics['total_requests']) * 100

                        metrics['avg_response_time'] = float(row.get('Average Response Time', 0))
                        metrics['median_response_time'] = float(row.get('Median Response Time', 0))
                        metrics['p95_response_time'] = float(row.get('95%', 0))
                        metrics['p99_response_time'] = float(row.get('99%', 0))
                        metrics['min_response_time'] = float(row.get('Min Response Time', 0))
                        metrics['max_response_time'] = float(row.get('Max Response Time', 0))
                        
                        rps_str = row.get('Requests/s', '0')
                        if rps_str:
                            try:
                                metrics['rps'] = float(rps_str)
                            except ValueError:
                                metrics['rps'] = 0.0
                        
                        break

                if metrics['total_requests'] == 0:
                    f.seek(0)
                    reader = csv.DictReader(f)
                    total_requests = 0
                    total_failures = 0
                    total_avg_time = 0.0
                    count = 0
                    
                    for row in reader:
                        if row.get('Type') == 'None':
                            continue
                        req_count = int(row.get('Request Count', 0))
                        fail_count = int(row.get('Failure Count', 0))
                        avg_time = float(row.get('Average Response Time', 0))
                        
                        if req_count > 0:
                            total_requests += req_count
                            total_failures += fail_count
                            total_avg_time += avg_time * req_count
                            count += req_count
                    
                    if total_requests > 0:
                        metrics['total_requests'] = total_requests
                        metrics['total_failures'] = total_failures
                        metrics['failure_rate'] = (total_failures / total_requests) * 100
                        metrics['avg_response_time'] = total_avg_time / count if count > 0 else 0
                        metrics['rps'] = total_requests / 300.0 
            
            if failures_csv_path and Path(failures_csv_path).exists():
                with open(failures_csv_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    failure_count = sum(1 for _ in reader)
                    if failure_count > metrics['total_failures']:
                        metrics['total_failures'] = failure_count
                        if metrics['total_requests'] > 0:
                            metrics['failure_rate'] = (metrics['total_failures'] / metrics['total_requests']) * 100
            
            metrics['valid'] = metrics['failure_rate'] < 1.0
            
        except Exception as e:
            metrics['error'] = str(e)
        
        return metrics
    
    def extract_rps_from_stdout(self, stdout: str) -> Optional[float]:
        patterns = [
            r'Total.*?RPS[:\s]+([\d.]+)',
            r'Requests/s[:\s]+([\d.]+)',
            r'RPS[:\s]+([\d.]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, stdout, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue
        
        return None
    
    def calculate_rps_from_metrics(self, total_requests: int, duration_seconds: float) -> float:
        if duration_seconds > 0:
            return total_requests / duration_seconds
        return 0.0
