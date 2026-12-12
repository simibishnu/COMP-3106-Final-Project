from pathlib import Path

from env.env import PuzzleEnvironment, PuzzleSolution, SolverAgent
from parser.parser import load_answer, load_puzzle
from solver.backtracking_algorithm import solve_puzzle

import time
import csv
import statistics

"""

Runs quantative experiments. 
main() runs all puzzles with the three heuristic modes and stores them in the results folder. 
check_corner_hypothesis() was also implemented to run the heuristic strategies on puzzles with a first row queen in a corner column.

"""

PROJECT_ROOT = Path(__file__).resolve().parent
PROBLEMS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "problems"
ANSWERS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "answers"
RESULTS_DIR = PROJECT_ROOT / "results"

problem_paths = sorted(PROBLEMS_DIR.glob("*.txt"), key=lambda path: int(path.stem))

def run_experiment(problem_paths, mode):

    results = []
    
    for problem_path in problem_paths:
        
        puzzle_grid = load_puzzle(problem_path)
        
        solution = PuzzleSolution(puzzle_grid)

        agent = SolverAgent(solution.N, solution.num_regions)
        env = PuzzleEnvironment(solution, agent)

        stats = {
            "recursive_calls": 0,
            "candidate_evaluations": 0,
            "candidates_skipped_predicted_infeasible": 0,
            "branches_pruned": 0,
            "branches_failed": 0,
            "max_depth": 0,
            "heuristic_time": 0.0,
            "unsuccessful_states": 0
        }

        start_time = time.perf_counter()
        
        solved = solve_puzzle(agent, env, mode, stats)
        
        execution_time = time.perf_counter() - start_time

        metrics = agent.get_metrics()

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
            "candidate_evaluations": stats["candidate_evaluations"],
            "candidates_skipped_predicted_infeasible": stats[
                "candidates_skipped_predicted_infeasible"
            ],
            "branches_pruned": stats["branches_pruned"],
            "branches_failed": stats["branches_failed"],
            "max_depth": stats["max_depth"],
            "heuristic_time": stats["heuristic_time"],
            "unsuccessful_states": stats["unsuccessful_states"],
        }

        results.append(puzzle_result)

    return results

    
def run_heuristic_experiments(problem_paths):
    return {
        "safety": run_experiment(problem_paths, "safety"),
        "information": run_experiment(problem_paths, "information"),
        "combined": run_experiment(problem_paths, "combined")
    }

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
        "avg_candidates_skipped_predicted_infeasible": statistics.mean(
            r["candidates_skipped_predicted_infeasible"]
            for r in puzzle_results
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

def has_first_row_corner_queen(answer_grid):
    if not answer_grid:
        raise ValueError("Answer grid must not be empty.")

    n = len(answer_grid)
    if any(len(row) != n for row in answer_grid):
        raise ValueError("Answer grid must be square.")

    return answer_grid[0][0] == 1 or answer_grid[0][n - 1] == 1


def select_first_row_corner_puzzles(problem_paths):
    selected_paths = []
    selection_rows = []

    for problem_path in problem_paths:
        answer_path = ANSWERS_DIR / problem_path.name
        if not answer_path.is_file():
            raise FileNotFoundError(f"Answer file not found: {answer_path}")

        answer_grid = load_answer(answer_path)
        n = len(answer_grid)
        if has_first_row_corner_queen(answer_grid):
            selected_paths.append(problem_path)
            selection_rows.append({
                "puzzle": problem_path.stem,
                "first_row_queen_column": (
                    1 if answer_grid[0][0] == 1 else n
                ),
            })

    return selected_paths, selection_rows


def check_corner_hypothesis(problem_paths, output_dir):
    corner_paths, selection_rows = select_first_row_corner_puzzles(problem_paths)
    if not corner_paths:
        raise ValueError("No puzzles have a first-row queen in a corner column.")

    output_dir.mkdir(parents=True, exist_ok=True)
    save_results_to_csv(selection_rows, output_dir / "selected_puzzles.csv")
    ", ".join(path.stem for path in corner_paths)

    corner_results = run_heuristic_experiments(corner_paths)
    for mode, puzzle_results in corner_results.items():
        corner_results_filename = output_dir / f"{mode}_results.csv"
        save_results_to_csv(puzzle_results, corner_results_filename)

    corner_summary_filename = output_dir / "heuristic_summary.csv"
    save_heuristic_summary_to_csv(corner_results, corner_summary_filename)


def main():
    heuristic_results = run_heuristic_experiments(problem_paths)

    for mode, puzzle_results in heuristic_results.items():
        heuristic_results_filename = RESULTS_DIR / f"{mode}_results.csv"
        save_results_to_csv(puzzle_results, heuristic_results_filename)

    heuristic_summary_filename = RESULTS_DIR / "heuristic_summary.csv"
    save_heuristic_summary_to_csv(heuristic_results, heuristic_summary_filename)

if __name__ == "__main__":
    main()
    #check_corner_hypothesis(problem_paths, RESULTS_DIR)