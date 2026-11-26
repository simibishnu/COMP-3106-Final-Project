import unittest
from pathlib import Path

from env.env import PuzzleEnvironment, PuzzleSolution, SolverAgent
from parser.parser import load_answer, load_puzzle
from solver.backtracking_algorithm import solve_puzzle


PROJECT_ROOT = Path(__file__).resolve().parent
PROBLEMS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "problems"
ANSWERS_DIR = PROJECT_ROOT / "puzzles" / "puzzle_text" / "answers"

class BacktrackingAlgorithmTests(unittest.TestCase):
    def test_solves_all_text_puzzles(self):
        problem_paths = sorted(PROBLEMS_DIR.glob("*.txt"), key=lambda path: int(path.stem))
        self.assertTrue(problem_paths, f"No puzzle files found in {PROBLEMS_DIR}")

        for problem_path in problem_paths:
            with self.subTest(puzzle_id=problem_path.stem):
                answer_path = ANSWERS_DIR / problem_path.name
                self.assertTrue(answer_path.is_file(), f"Missing answer: {answer_path}")

                puzzle_grid = load_puzzle(problem_path)
                answer_grid = load_answer(answer_path)
                solution = PuzzleSolution(puzzle_grid)
                self.assertTrue(solution.is_solved(answer_grid))

                agent = SolverAgent(solution.N, solution.num_regions)
                environment = PuzzleEnvironment(solution, agent)

                self.assertTrue(solve_puzzle(agent, environment))
                self.assertTrue(environment.is_solved())


if __name__ == "__main__":
    unittest.main()
