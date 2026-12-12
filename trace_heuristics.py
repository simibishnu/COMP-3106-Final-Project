import argparse
import json
import time
from pathlib import Path

from env.env import PuzzleEnvironment, PuzzleSolution, SolverAgent
from parser.parser import load_puzzle
from solver.backtracking_algorithm import solve_puzzle


"""

Runs the solver on a specified puzzle using all three modes and writes the full search path with all decisions for each in JSONL format.

"""

PROJECT_ROOT = Path(__file__).resolve().parent
PROBLEMS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "problems"


def run_trace(puzzle_id: int, mode: str, output_dir: Path) -> Path:
    puzzle_path = PROBLEMS_DIR / f"{puzzle_id}.txt"
    if not puzzle_path.is_file():
        raise FileNotFoundError(f"Puzzle file not found: {puzzle_path}")

    puzzle_grid = load_puzzle(puzzle_path)
    solution = PuzzleSolution(puzzle_grid)
    agent = SolverAgent(solution.N, solution.num_regions)
    environment = PuzzleEnvironment(solution, agent)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"puzzle_{puzzle_id}_{mode}.jsonl"

    stats = {
        "recursive_calls": 0,
        "candidate_evaluations": 0,
        "candidates_skipped_predicted_infeasible": 0,
        "branches_pruned": 0,
        "branches_failed": 0,
        "max_depth": 0,
        "heuristic_time": 0.0,
        "unsuccessful_states": 0,
    }

    with output_path.open("w", encoding="utf-8") as trace_file:
        def write_event(event: dict) -> None:
            record = {"puzzle": puzzle_id, "mode": mode, **event}
            trace_file.write(json.dumps(record) + "\n")

        write_event({
            "event": "run_start",
            "puzzle": puzzle_id,
            "mode": mode,
        })
        start_time = time.perf_counter()
        solved = solve_puzzle(
            agent,
            environment,
            mode=mode,
            stats=stats,
            on_trace=write_event,
        )
        elapsed_seconds = time.perf_counter() - start_time
        write_event({
            "event": "run_end",
            "puzzle": puzzle_id,
            "mode": mode,
            "solved": solved,
            "elapsed_seconds": elapsed_seconds,
            "stats": stats,
        })

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write per-decision traces for all heuristic modes."
    )
    parser.add_argument("puzzle_id", type=int)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results" / "traces",
    )
    args = parser.parse_args()

    for mode in ("safety", "information", "combined"):
        output_path = run_trace(args.puzzle_id, mode, args.output_dir)
        print(output_path)


if __name__ == "__main__":
    main()
