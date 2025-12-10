import random
import copy
from typing import List, Dict, Any, Tuple, Callable, Optional
import json
import re


class Individual:
    def __init__(self, genes: Dict[str, Any]):
        self.genes = genes
        self.fitness = 0.0  # Приспособленность (RPS)
        self.metrics = {}  # Дополнительные метрики
    
    def __repr__(self):
        return f"Individual(fitness={self.fitness:.2f}, genes={self.genes})"


class GeneticOptimizer:
    def __init__(self,
                 fitness_function: Callable[[Dict[str, Any]], Tuple[float, Dict[str, Any]]],
                 param_ranges: Dict[str, Tuple[Any, Any]],
                 population_size: int = 10,
                 crossover_prob: float = 0.7,
                 mutation_prob: float = 0.2,
                 elite_size: int = 2,
                 tournament_size: int = 3,
                 initial_config: Optional[Dict[str, Any]] = None):
        
        self.fitness_function = fitness_function
        self.param_ranges = param_ranges
        self.population_size = population_size
        self.crossover_prob = crossover_prob
        self.mutation_prob = mutation_prob
        self.elite_size = elite_size
        self.tournament_size = tournament_size
        self.initial_config = initial_config
        
        self.population: List[Individual] = []
        self.generation = 0
        self.history: List[Dict[str, Any]] = []
    
    def _parse_memory_value(self, value: str) -> Tuple[int, str]:
        """Парсинг значения памяти: возвращает (число, единица_измерения)."""
        value = value.strip().upper()
        match = re.match(r'^(\d+)(KB|MB|GB)$', value)
        if match:
            num = int(match.group(1))
            unit = match.group(2)
            return num, unit
        # Fallback для старых форматов (M, G)
        if value.endswith('M'):
            return int(value[:-1]), 'MB'
        elif value.endswith('G'):
            return int(value[:-1]), 'GB'
        return int(value), 'MB'
    
    def _generate_memory_value(self, min_val: str, max_val: str) -> str:
        """Генерация случайного значения памяти в указанном диапазоне."""
        min_num, min_unit = self._parse_memory_value(min_val)
        max_num, max_unit = self._parse_memory_value(max_val)
        
        # Конвертируем в байты для сравнения
        unit_multipliers = {'KB': 1, 'MB': 1024, 'GB': 1024 * 1024}
        min_bytes = min_num * unit_multipliers.get(min_unit, 1024)
        max_bytes = max_num * unit_multipliers.get(max_unit, 1024 * 1024)
        
        # Генерируем случайное значение в байтах
        random_bytes = random.randint(min_bytes, max_bytes)
        
        # Выбираем подходящую единицу измерения
        if random_bytes >= unit_multipliers['GB'] and max_unit == 'GB':
            value = random_bytes // unit_multipliers['GB']
            unit = 'GB'
        elif random_bytes >= unit_multipliers['MB']:
            value = random_bytes // unit_multipliers['MB']
            unit = 'MB'
        else:
            value = random_bytes // unit_multipliers['KB']
            unit = 'KB'
        
        return f"{value}{unit}"
    
    def _create_random_individual(self) -> Individual:
        genes = {}
        
        for param_name, (min_val, max_val) in self.param_ranges.items():
            if isinstance(min_val, (int, float)):
                if isinstance(min_val, int) and isinstance(max_val, int):
                    genes[param_name] = random.randint(min_val, max_val)
                else:
                    genes[param_name] = random.uniform(min_val, max_val)
            elif isinstance(min_val, str):
                # Обработка строковых значений с единицами измерения (MB, GB, KB)
                if re.match(r'^\d+(KB|MB|GB)$', min_val.upper()):
                    genes[param_name] = self._generate_memory_value(min_val, max_val)
                else:
                    genes[param_name] = random.choice([min_val, max_val])
            else:
                genes[param_name] = random.choice([min_val, max_val])
        
        return Individual(genes)
    
    def initialize_population(self, initial_config: Optional[Dict[str, Any]] = None):
        self.population = []

        if initial_config:
            initial_individual = Individual(initial_config)
            self.population.append(initial_individual)
        
        remaining_size = self.population_size - len(self.population)
        self.population.extend([self._create_random_individual() for _ in range(remaining_size)])
        self.generation = 0
    
    def evaluate_population(self):
        for individual in self.population:
            if individual.fitness == 0.0:
                fitness, metrics = self.fitness_function(individual.genes)
                individual.fitness = fitness
                individual.metrics = metrics
    
    def _tournament_selection(self) -> Individual:
        tournament = random.sample(self.population, self.tournament_size)
        return max(tournament, key=lambda x: x.fitness)
    
    def _crossover(self, parent1: Individual, parent2: Individual) -> Tuple[Individual, Individual]:
        if random.random() > self.crossover_prob:
            return copy.deepcopy(parent1), copy.deepcopy(parent2)
        
        child1_genes = {}
        child2_genes = {}
        
        params = list(self.param_ranges.keys())
        crossover_point = random.randint(1, len(params) - 1)
        
        for i, param in enumerate(params):
            if i < crossover_point:
                child1_genes[param] = parent1.genes[param]
                child2_genes[param] = parent2.genes[param]
            else:
                child1_genes[param] = parent2.genes[param]
                child2_genes[param] = parent1.genes[param]
        
        return Individual(child1_genes), Individual(child2_genes)
    
    def _mutate(self, individual: Individual):
        for param_name, (min_val, max_val) in self.param_ranges.items():
            if random.random() < self.mutation_prob:
                if isinstance(min_val, (int, float)):
                    if isinstance(min_val, int) and isinstance(max_val, int):
                        individual.genes[param_name] = random.randint(min_val, max_val)
                    else:
                        individual.genes[param_name] = random.uniform(min_val, max_val)
                elif isinstance(min_val, str):
                    # Обработка строковых значений с единицами измерения (MB, GB, KB)
                    if re.match(r'^\d+(KB|MB|GB)$', min_val.upper()):
                        individual.genes[param_name] = self._generate_memory_value(min_val, max_val)
                    else:
                        individual.genes[param_name] = random.choice([min_val, max_val])
                individual.fitness = 0.0
    
    def evolve(self):
        self.evaluate_population()

        self.population.sort(key=lambda x: x.fitness, reverse=True)
        
        best = self.population[0]
        avg_fitness = sum(ind.fitness for ind in self.population) / len(self.population)
        self.history.append({
            'generation': self.generation,
            'best_fitness': best.fitness,
            'avg_fitness': avg_fitness,
            'best_individual': copy.deepcopy(best.genes),
            'best_metrics': copy.deepcopy(best.metrics)
        })
        
        new_population = []

        elite = self.population[:self.elite_size]
        new_population.extend([copy.deepcopy(ind) for ind in elite])

        while len(new_population) < self.population_size:
            parent1 = self._tournament_selection()
            parent2 = self._tournament_selection()
            
            child1, child2 = self._crossover(parent1, parent2)
            
            self._mutate(child1)
            self._mutate(child2)
            
            new_population.append(child1)
            if len(new_population) < self.population_size:
                new_population.append(child2)
        
        self.population = new_population[:self.population_size]
        self.generation += 1
    
    def run(self, max_generations: int = 10, convergence_threshold: float = 0.01) -> Individual:
        self.initialize_population(self.initial_config)
        
        best_fitness_history = []
        
        for gen in range(max_generations):
            print(f"Поколение {gen + 1}/{max_generations}: оценка конфигураций...")
            self.evolve()
            
            best = self.population[0]
            best_fitness_history.append(best.fitness)
            
            avg_fitness = sum(ind.fitness for ind in self.population) / len(self.population)
            print(f"Поколение {gen + 1}/{max_generations}: лучший RPS={best.fitness:.2f}, средний RPS={avg_fitness:.2f}")

            if len(best_fitness_history) >= 3:
                recent_improvement = best_fitness_history[-1] - best_fitness_history[-3]
                if recent_improvement < convergence_threshold * best_fitness_history[-1]:
                    break

        self.evaluate_population()
        self.population.sort(key=lambda x: x.fitness, reverse=True)
        
        return self.population[0]
    
    def save_history(self, filepath: str):
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.history, f, indent=2, ensure_ascii=False, default=str)
    
    def get_best_config(self) -> Dict[str, Any]:
        if not self.population:
            return {}
        
        self.evaluate_population()
        self.population.sort(key=lambda x: x.fitness, reverse=True)
        return self.population[0].genes
