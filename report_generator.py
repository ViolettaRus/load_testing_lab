import json
import os
import matplotlib
matplotlib.use('Agg')  # Для работы без GUI
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime


class ReportGenerator:
    def __init__(self, output_dir: str = "results"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    def generate_report(self, 
                       optimization_history: List[Dict[str, Any]],
                       best_config: Dict[str, Any],
                       initial_config: Dict[str, Any],
                       initial_rps: float) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_dir = Path(self.output_dir) / f"report_{timestamp}"
        report_dir.mkdir(exist_ok=True)

        self._plot_fitness_history(optimization_history, report_dir)
        self._plot_parameter_evolution(optimization_history, report_dir)
        self._plot_improvement(optimization_history, initial_rps, report_dir)

        html_path = self._generate_html_report(
            optimization_history,
            best_config,
            initial_config,
            initial_rps,
            report_dir
        )
        
        return str(html_path)
    
    def _plot_fitness_history(self, history: List[Dict[str, Any]], output_dir: Path):
        generations = [h['generation'] for h in history]
        best_fitness = [h['best_fitness'] for h in history]
        avg_fitness = [h['avg_fitness'] for h in history]
        
        plt.figure(figsize=(10, 6))
        plt.plot(generations, best_fitness, 'b-o', label='Лучшая приспособленность (RPS)', linewidth=2)
        plt.plot(generations, avg_fitness, 'r--s', label='Средняя приспособленность (RPS)', linewidth=2)
        plt.xlabel('Поколение')
        plt.ylabel('RPS (Requests Per Second)')
        plt.title('История оптимизации: Приспособленность по поколениям')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        
        filepath = output_dir / 'fitness_history.png'
        plt.savefig(filepath, dpi=150)
        plt.close()
    
    def _plot_parameter_evolution(self, history: List[Dict[str, Any]], output_dir: Path):
        if not history:
            return
        
        param_names = list(history[0]['best_individual'].keys())

        n_params = len(param_names)
        cols = 3
        rows = (n_params + cols - 1) // cols
        
        fig, axes = plt.subplots(rows, cols, figsize=(15, 5 * rows))
        if n_params == 1:
            axes = [axes]
        else:
            axes = axes.flatten()
        
        generations = [h['generation'] for h in history]
        
        def _to_numeric(v):
            """Преобразование значений параметров к числовому виду для графиков."""
            try:
                if isinstance(v, (int, float)):
                    return float(v)
                if isinstance(v, str):
                    s = v.strip().upper()
                    # Обрабатываем значения с суффиксами
                    if s.endswith(("MB", "M")):
                        return float(s.replace("MB", "").replace("M", ""))
                    if s.endswith(("GB", "G")):
                        base = float(s.replace("GB", "").replace("G", ""))
                        return base * 1024
                    if s.endswith(("KB", "K")):
                        base = float(s.replace("KB", "").replace("K", ""))
                        return base / 1024
                # если не смогли преобразовать — пропускаем
                return None
            except Exception:
                return None

        for idx, param_name in enumerate(param_names):
            ax = axes[idx]
            param_values = []
            
            for h in history:
                value = h['best_individual'][param_name]
                num_val = _to_numeric(value)
                # пропускаем неподдающиеся значения, чтобы не падать
                param_values.append(num_val if num_val is not None else 0.0)
            
            ax.plot(generations, param_values, 'g-o', linewidth=2)
            ax.set_xlabel('Поколение')
            ax.set_ylabel(param_name)
            ax.set_title(f'Эволюция параметра: {param_name}')
            ax.grid(True, alpha=0.3)
        
        for idx in range(n_params, len(axes)):
            axes[idx].axis('off')
        
        plt.tight_layout()
        filepath = output_dir / 'parameter_evolution.png'
        plt.savefig(filepath, dpi=150)
        plt.close()
    
    def _plot_improvement(self, history: List[Dict[str, Any]], initial_rps: float, output_dir: Path):
        """График улучшения относительно начальной конфигурации."""
        generations = [h['generation'] for h in history]
        improvements = [(h['best_fitness'] - initial_rps) / initial_rps * 100 for h in history]
        
        plt.figure(figsize=(10, 6))
        plt.plot(generations, improvements, 'g-o', linewidth=2, markersize=8)
        plt.axhline(y=0, color='r', linestyle='--', linewidth=1, label='Начальный уровень')
        plt.xlabel('Поколение')
        plt.ylabel('Улучшение RPS (%)')
        plt.title('Прирост производительности относительно начальной конфигурации')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        
        filepath = output_dir / 'improvement.png'
        plt.savefig(filepath, dpi=150)
        plt.close()
    
    def _generate_html_report(self,
                             history: List[Dict[str, Any]],
                             best_config: Dict[str, Any],
                             initial_config: Dict[str, Any],
                             initial_rps: float,
                             output_dir: Path) -> Path:
        """Генерация HTML отчета."""
        best_rps = history[-1]['best_fitness'] if history else initial_rps
        improvement = ((best_rps - initial_rps) / initial_rps * 100) if initial_rps > 0 else 0
        
        html_content = f"""
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Отчет об оптимизации конфигурации</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 3px solid #4CAF50;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #555;
            margin-top: 30px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }}
        th {{
            background-color: #4CAF50;
            color: white;
        }}
        tr:nth-child(even) {{
            background-color: #f2f2f2;
        }}
        .metric {{
            background-color: #e8f5e9;
            padding: 15px;
            border-radius: 5px;
            margin: 10px 0;
        }}
        .improvement {{
            color: #4CAF50;
            font-weight: bold;
            font-size: 1.2em;
        }}
        img {{
            max-width: 100%;
            height: auto;
            margin: 20px 0;
            border: 1px solid #ddd;
            border-radius: 4px;
        }}
        .config-comparison {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin: 20px 0;
        }}
        .config-box {{
            border: 2px solid #ddd;
            padding: 15px;
            border-radius: 5px;
        }}
        .best-config {{
            border-color: #4CAF50;
            background-color: #f1f8f4;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Отчет об автоматизированном поиске конфигураций</h1>
        
        <div class="metric">
            <h2>Результаты оптимизации</h2>
            <p><strong>Начальный RPS:</strong> {initial_rps:.2f}</p>
            <p><strong>Оптимальный RPS:</strong> {best_rps:.2f}</p>
            <p class="improvement"><strong>Прирост производительности:</strong> {improvement:.2f}%</p>
            <p><strong>Количество поколений:</strong> {len(history)}</p>
        </div>
        
        <h2>Сравнение конфигураций</h2>
        <div class="config-comparison">
            <div class="config-box">
                <h3>Начальная конфигурация</h3>
                <table>
                    <tr><th>Параметр</th><th>Значение</th></tr>
"""
        
        for param, value in initial_config.items():
            html_content += f"                    <tr><td>{param}</td><td>{value}</td></tr>\n"
        
        html_content += """
                </table>
            </div>
            <div class="config-box best-config">
                <h3>Оптимальная конфигурация</h3>
                <table>
                    <tr><th>Параметр</th><th>Значение</th></tr>
"""
        
        for param, value in best_config.items():
            html_content += f"                    <tr><td>{param}</td><td>{value}</td></tr>\n"
        
        html_content += f"""
                </table>
            </div>
        </div>
        
        <h2>Графики оптимизации</h2>
        <h3>История приспособленности</h3>
        <img src="fitness_history.png" alt="История приспособленности">
        
        <h3>Эволюция параметров</h3>
        <img src="parameter_evolution.png" alt="Эволюция параметров">
        
        <h3>Прирост производительности</h3>
        <img src="improvement.png" alt="Прирост производительности">
        
        <h2>История поколений</h2>
        <table>
            <tr>
                <th>Поколение</th>
                <th>Лучший RPS</th>
                <th>Средний RPS</th>
                <th>Улучшение (%)</th>
            </tr>
"""
        
        for h in history:
            gen_improvement = ((h['best_fitness'] - initial_rps) / initial_rps * 100) if initial_rps > 0 else 0
            html_content += f"""
            <tr>
                <td>{h['generation']}</td>
                <td>{h['best_fitness']:.2f}</td>
                <td>{h['avg_fitness']:.2f}</td>
                <td>{gen_improvement:.2f}%</td>
            </tr>
"""
        
        html_content += """
        </table>
        
        <footer style="margin-top: 40px; padding-top: 20px; border-top: 1px solid #ddd; color: #777;">
            <p>Отчет сгенерирован: """ + datetime.now().strftime("%Y-%m-%d %H:%M:%S") + """</p>
        </footer>
    </div>
</body>
</html>
"""
        
        html_path = output_dir / 'report.html'
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return html_path
