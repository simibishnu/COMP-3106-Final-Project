from pathlib import Path

from parser.parser import load_puzzle, load_answer
from env.env import PuzzleSolution, SolverAgent

#test using 170.txt
PROJECT_ROOT = Path(__file__).resolve().parent

def update_agent_observations(agent, solution):
    observed_regions = solution.get_observed_regions(agent.visible_regions)
    agent.update_observed_regions(observed_regions)

def save_solution_to_file(solution, agent, filepath):
    formatted_grid = solution.formatted_solution(agent.queen_grid)
    with open(filepath, "w", encoding="utf-8") as f:
        for row in formatted_grid:
            f.write(",".join(row)+"\n")

def test():
    puzzle_grid = load_puzzle(PROJECT_ROOT / "puzzles" / "puzzle_text" / "problems" / "170.txt")
    answer_grid = load_answer(PROJECT_ROOT / "puzzles" / "puzzle_text" / "answers" / "170.txt")

    #the puzzle grid should be 8x8
    assert len(puzzle_grid) == 8 and len(puzzle_grid[0]) == 8, "puzzle is a 8x8 grid"

    #getting the positions of the queen from the answer grid
    queen_pos = [
        (r,c)
        for r in range(len(answer_grid))
        for c in range(len(answer_grid[0]))
        if answer_grid[r][c] == 1
    ]

    #verifying that 8 queens were found in the answer grid
    assert len(queen_pos) == 8, "should be 8 queens"

    #testing the environment
    solution = PuzzleSolution(puzzle_grid)
    agent = SolverAgent(solution.N, solution.num_regions)
    obs = agent.reset()

    print("Initial Observation:")
    agent.print_observed_grid()

    #big N should be 8, so the grid is 8x8
    assert obs["N"] == 8, "8x8 grid"

    #should be 8 queens 
    assert obs["num_queens_target"] == 8, "8 queens"
    assert all(cell == -1 for row in obs["observed_regions"] for cell in row), "no region should be visible at the start"

    #test region reveal
    assert agent.information_gained_count(0,0) == 4
    assert agent.information_gained_count(0,4) == 6
    assert agent.information_gained_count(3,3) == 9

    #placing queens from the answer grid
    for r,c in queen_pos:
        assert agent.is_safe(r,c)
        agent.place_queen(r,c)
        update_agent_observations(agent, solution)

    print("Updated observed grid:")
    agent.print_observed_grid()

    #if the last queen (at 8,8) is removed, the puzzle is not solved    
    last_r, last_c = queen_pos[-1]
    agent.remove_queen(last_r, last_c)
    assert not agent.is_solved()

    #placing a queen at (7,6) breaks the rules so the puzzle is not solved
    agent.place_queen(7,6)
    update_agent_observations(agent, solution)
    assert not agent.is_solved()

    #remove the queen at (7,6)
    agent.remove_queen(7,6)
    #place the last queen from the answer grid back
    agent.place_queen(last_r, last_c)

    #all the queens are in the right place now
    assert agent.is_solved()

    save_solution_to_file(solution, agent, "test_answer.txt")
    
if __name__ == "__main__":
    test()

