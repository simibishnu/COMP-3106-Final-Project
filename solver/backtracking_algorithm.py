import heapq

from env.env import PuzzleEnvironment, SolverAgent

"""
CSP backtracking algorithm for solving partially observable LinkedIn Queens problem.
Components
    Variables/domains
        - regions (1 to N)
        - queens (0 or 1)
    Constraints
        - no two queens can be in the same row, column, or adjacent to each other
        - no two queens can be in the same region
        - all queens must be placed on the board

Backtracking algorithm
    - initialize environment (answer grid, partially observable grid, search history, action count)
    - assign queen to a position
    - update agent's knowledge of the board (observed regions)
    - check if the assignment is valid (no conflicts)
    - if valid, move to the next variable (next queen)
    - if not valid, backtrack and try the next value for the previous variable (previous queen)
    - repeat until all queens are placed or no valid assignments remain
"""
def select_next_row(agent: SolverAgent) -> tuple[int, list[tuple[int, int]]]:
    """
    Select the next row to place a queen based on the fewest feasible candidates.
    Returns a tuple of the selected row index and a list of candidate column indices.
    """
    min_candidates = float('inf')
    selected_row = -1
    candidates = []

    for r in range(agent.N):
        if 1 in agent.queen_grid[r]:
            continue  # Skip rows that already have a queen

        current_candidates = [
            (r, c) for c in range(agent.N) if agent.is_safe(r, c)
        ]

        if len(current_candidates) < min_candidates:
            min_candidates = len(current_candidates)
            selected_row = r
            candidates = current_candidates

    return selected_row, candidates

def has_feasible_completion(agent: SolverAgent) -> bool:
    """
    Check if there is a feasible completion of the puzzle given the current state.
    This function checks if there are enough safe positions left to place the remaining queens.
    """
    remaining_queens = agent.num_regions - sum(row.count(1) for row in agent.queen_grid)
    safe_positions = sum(
        1 for r in range(agent.N) for c in range(agent.N) if agent.is_safe(r, c)
    )
    return safe_positions >= remaining_queens

def solve_puzzle(agent: SolverAgent, env:PuzzleEnvironment):
    # Check whether a valid solution has been found
    if env.is_solved():
        return True

    # Stop if all queens have already been placed
    queens = sum(row.count(1) for row in agent.queen_grid)

    if queens == agent.num_regions:
        return False

    # Select an unoccupied row with the fewest
    # currently feasible candidate cells
    row, candidates = select_next_row(agent)

    if not candidates:
        return False

    # Explore promising placements first
    candidates.sort(
        key=lambda cell: agent.information_gained_count(
            cell[0], cell[1]
        ),
        reverse=True
    )

    for r, c in candidates:

        # Knowledge may have changed since candidates
        # were generated, so check safety again
        if not agent.is_safe(r, c):
            continue

        # Execute placement and receive observations
        env.place_queen(r, c)

        # Check whether a completion is still possible
        if has_feasible_completion(agent):

            # Recursively continue searching
            if solve_puzzle(agent, env):
                return True

        # Dead end: reverse the previous placement
        env.remove_queen(r, c)

    # All candidates have been exhausted
    return False