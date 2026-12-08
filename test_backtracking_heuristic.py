from pathlib import Path
import unittest
from unittest.mock import patch

from env.env import PuzzleEnvironment, PuzzleSolution, SolverAgent
from parser.parser import load_puzzle
from solver.backtracking_algorithm import evaluate_safety, heuristic, solve_puzzle


class BacktrackingHeuristicTests(unittest.TestCase):
    def test_safety_evaluation_uses_only_known_observations(self):
        solution = PuzzleSolution([[0, 0, 1], [0, 1, 1], [0, 1, 2]])
        agent = SolverAgent(solution.N, solution.num_regions)
        original_grid = [row[:] for row in agent.queen_grid]
        original_observations = [row[:] for row in agent.observed_regions]

        with patch.object(
            solution,
            "get_observed_regions",
            side_effect=AssertionError("heuristic accessed hidden regions"),
        ):
            evaluate_safety(agent, 0, 0)
            heuristic(agent, 0, 0)

        self.assertEqual(agent.queen_grid, original_grid)
        self.assertEqual(agent.observed_regions, original_observations)


if __name__ == "__main__":
    unittest.main()
