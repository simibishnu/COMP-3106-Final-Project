from pathlib import Path

from env.env import PuzzleEnvironment, PuzzleSolution, SolverAgent
from parser.parser import load_puzzle
from solver.backtracking_algorithm import solve_puzzle

import time
import csv
import statistics

PROJECT_ROOT = Path(__file__).resolve().parent
PROBLEMS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "problems"
ANSWERS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "answers"
RESULTS_DIR = PROJECT_ROOT / "results"

problem_paths = sorted(PROBLEMS_DIR.glob("*.txt"), key=lambda path: int(path.stem))

def run_experiment(problem_paths, mode, alpha=0.5):

    results = []
    
    for problem_path in problem_paths:
        
        puzzle_grid = load_puzzle(problem_path)
        
        solution = PuzzleSolution(puzzle_grid)

        agent = SolverAgent(solution.N, solution.num_regions)
        env = PuzzleEnvironment(solution, agent)

        stats = {
            "attempted_scores": [],
            "recursive_calls": 0,
            "candidate_evaluations": 0,
            "branches_pruned": 0,
            "branches_failed": 0,
            "max_depth": 0,
            "heuristic_time": 0.0,
            "dead_ends": 0,
            "unsuccessful_states": 0
        }

        start_time = time.perf_counter()
        
        solved = solve_puzzle(agent, env, mode, alpha, stats)
        
        execution_time = time.perf_counter() - start_time

        metrics = agent.get_metrics()

        scores = stats["attempted_scores"]
        
        if scores:
            avg_information = sum(
                s["information_gained"] for s in scores
            ) / len(scores)

            avg_safety = sum(
                s["safety"] for s in scores
            )/len(scores)

        else:
            avg_information = 0
            avg_safety = 0

        information_revealed = sum(
            sum(row) for row in agent.visible_regions
        )

        puzzle_result = {
            "puzzle": problem_path.stem,
            "solved": solved,
            "execution_time": execution_time,
            "recursive_calls": stats["recursive_calls"],
            "placements": metrics["total_placements"],
            "removals": metrics["total_removals"],
            "total_moves": metrics["total_moves"],
            "information_revealed": information_revealed,
            "information_efficiency": (information_revealed) / metrics["total_placements"] if metrics["total_placements"] > 0 else 0,
            "candidate_evaluations": stats["candidate_evaluations"],
            "branches_pruned": stats["branches_pruned"],
            "branches_failed": stats["branches_failed"],
            "max_depth": stats["max_depth"],
            "heuristic_time": stats["heuristic_time"],
            "dead_ends": stats["dead_ends"],
            "unsuccessful_states": stats["unsuccessful_states"],
            "avg_information_score": avg_information,
            "avg_safety_score": avg_safety 
        }

        results.append(puzzle_result)

    return results

    
def run_heuristic_experiments(problem_paths, alpha=0.5):
    return {
        "safety": run_experiment(problem_paths, "safety"),
        "information": run_experiment(problem_paths, "information"),
        "combined": run_experiment(problem_paths, "combined", alpha)
    }

def run_alpha_experiments(problem_paths):

    results = {}

    for alpha in [0.00, 0.25, 0.50, 0.75, 1.00]:
        results[f"{alpha}"] = run_experiment(problem_paths, "combined", alpha)

    return results

def calculate_summary_metrics(total, solved_count, puzzle_results):

    return {
        "success_rate": (solved_count /total)*100,
        
        "avg_execution_time": statistics.mean(
            r["execution_time"] for r in puzzle_results
        ),

        "median_execution_time": statistics.median(
            r["execution_time"] for r in puzzle_results
        ),
        "std_execution_time": (statistics.stdev(
            r["execution_time"] for r in puzzle_results) 
            if len(puzzle_results) > 1 else 0 
        ),
        "avg_recursive_calls": statistics.mean(
            r["recursive_calls"] for r in puzzle_results
        ),
        "median_recursive_calls": statistics.median(
            r["recursive_calls"] for r in puzzle_results
        ),
        "avg_placements": statistics.mean(
            r["placements"] for r in puzzle_results
        ),
        "avg_removals": statistics.mean(
            r["removals"] for r in puzzle_results
        ),
        "avg_information_revealed": statistics.mean(
            r["information_revealed"] for r in puzzle_results
        ),
        "avg_candidate_evaluations": statistics.mean(
            r["candidate_evaluations"] for r in puzzle_results
        ),
        "avg_branches_pruned": statistics.mean(
            r["branches_pruned"] for r in puzzle_results
        ),
        "avg_branches_failed": statistics.mean(
            r["branches_failed"] for r in puzzle_results
        ),
        "avg_max_search_depth": statistics.mean(
            r["max_depth"] for r in puzzle_results
        ),
        "avg_heuristic_time": statistics.mean(
            r["heuristic_time"] for r in puzzle_results
        ),
        "avg_dead_ends": statistics.mean(
            r["dead_ends"] for r in puzzle_results
        ),
        "unsuccessful_states": statistics.mean(
            r["unsuccessful_states"] for r in puzzle_results
        )
    }
    
def save_results_to_csv(results, filename):
    if not results:
        return
    fieldnames = results[0].keys()

    with open(filename, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames
        )
        writer.writeheader()
        writer.writerows(results)

def save_heuristic_summary_to_csv(results, filename):
    summary = []
    for mode, puzzle_results in results.items():
        total = len(puzzle_results)

        if total == 0:
            continue

        solved_count = sum(
            result["solved"] for result in puzzle_results
        )

        summary_metrics = calculate_summary_metrics(total, solved_count, puzzle_results)
        mode_summary = {"heuristic": mode}
        mode_summary.update(summary_metrics)
        summary.append(mode_summary)

    save_results_to_csv(summary, filename)

def save_alpha_summary_to_csv(results, filename):
    summary = []
    for alpha, puzzle_results in results.items():
        total = len(puzzle_results)
        
        if total == 0:
            continue
        
        solved_count = sum(
            result["solved"] for result in puzzle_results
        )

        summary_metrics = calculate_summary_metrics(total, solved_count, puzzle_results)
        alpha_summary = {"alpha": alpha}
        alpha_summary.update(summary_metrics)
        summary.append(alpha_summary)

    save_results_to_csv(summary, filename)

    
def main():
    heuristic_results = run_heuristic_experiments(problem_paths)

    for mode, puzzle_results in heuristic_results.items():
        heuristic_results_filename = RESULTS_DIR / f"{mode}_results.csv"
        save_results_to_csv(puzzle_results, heuristic_results_filename)

    heuristic_summary_filename = RESULTS_DIR / "heuristic_summary.csv"
    save_heuristic_summary_to_csv(heuristic_results, heuristic_summary_filename)

    alpha_results = run_alpha_experiments(problem_paths)

    for alpha, puzzle_results in alpha_results.items():
        alpha_results_filename = RESULTS_DIR / f"{alpha}_results.csv"
        save_results_to_csv(puzzle_results, alpha_results_filename)

    alpha_summary_filename = RESULTS_DIR / "alpha_summary.csv"
    save_alpha_summary_to_csv(alpha_results, alpha_summary_filename)

if __name__ == "__main__":
    main()