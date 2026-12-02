import time
from typing import Callable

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
    Check whether remaining rows can be assigned distinct safe columns.
    Used to prune branches in the backtracking search.
    Returns True if a feasible completion exists, False otherwise.
    """
    row_domains = []

    for r in range(agent.N):
        if 1 in agent.queen_grid[r]:
            continue

        safe_columns = [
            c for c in range(agent.N) if agent.is_safe(r, c)
        ]
        if not safe_columns:
            return False
        row_domains.append((r, safe_columns))

    domains_by_row = dict(row_domains)
    matched_rows_by_column = {}

    def assign_column(row: int, visited_columns: set[int]) -> bool:
        for column in domains_by_row[row]:
            if column in visited_columns:
                continue
            visited_columns.add(column)

            matched_row = matched_rows_by_column.get(column)
            if matched_row is None or assign_column(matched_row, visited_columns):
                matched_rows_by_column[column] = row
                return True

        return False

    for row, _ in sorted(row_domains, key=lambda item: len(item[1])):
        if not assign_column(row, set()):
            return False

    return True

def has_feasible_completion_with_state(N: int, queen_grid: list[list[int]], observed_regions: list[list[int]]) -> bool:
    """
    Check whether remaining rows can be assigned distinct safe columns, given an explicit simulated queen grid and view.
    Used while evaluating the safety of a candidate placement without modifying the agent's actual state.
    Returns True if a feasible completion exists, False otherwise.
    """
    row_domains = []

    for r in range(N):
        if 1 in queen_grid[r]:
            continue

        safe_columns = [
            c for c in range(N) 
            if is_safe_with_state(N, queen_grid, observed_regions, r, c)
        ]
        if not safe_columns:
            return False
        row_domains.append((r, safe_columns))

    domains_by_row = dict(row_domains)
    matched_rows_by_column = {}

    def assign_column(row: int, visited_columns: set[int]) -> bool:
        for column in domains_by_row[row]:
            if column in visited_columns:
                continue
            visited_columns.add(column)

            matched_row = matched_rows_by_column.get(column)
            if matched_row is None or assign_column(matched_row, visited_columns):
                matched_rows_by_column[column] = row
                return True

        return False

    for row, _ in sorted(row_domains, key=lambda item: len(item[1])):
        if not assign_column(row, set()):
            return False

    return True

def candidate_sort_key(scores: dict, mode: str) -> tuple:
    """
    Generate a sort key for candidates based on the selected mode.
    Returns a tuple of values to sort by, in order of priority.
    """

    #In "combined" mode, prioritize candidates that maintain a feasible completion and reveal more information
    if mode == "combined":
        return (
            scores["is_completable"],
            scores["information_gained"],
            scores["minimum_future_options"],
            scores.get("average_future_options", 0.0),
        )

    # In "safety" mode, prioritize candidates that maintain a feasible completion
    if mode == "safety":
        return (
            scores["is_completable"],
            scores["minimum_future_options"],
            scores.get("average_future_options", 0.0),
        )
    # In "information" mode, prioritize candidates that reveal more information
    return (scores["information_gained"],)

def solve_puzzle(
    agent: SolverAgent,
    env: PuzzleEnvironment,
    mode="combined",
    stats=None,
    on_step: Callable[[str, tuple[int, int], list[list[int]], int, int], None] | None = None,
):
    """
    The main backtracking search function. Recursively attempts to place queens on the board, exploring candidates based on the selected heuristic mode.
    Returns True if a solution is found, False otherwise.
    """

    #for the visualizer
    def notify_step(action, r, c):
        if on_step is not None:
            board = [row[:] for row in agent.queen_grid]
            metrics = agent.get_metrics()
            on_step(action, (r, c), board, metrics["total_placements"], metrics["total_removals"])

    #stats dictionary
    if stats is None:
        stats = {
            "recursive_calls": 0,
            "candidate_evaluations": 0,
            "branches_pruned": 0,
            "branches_failed": 0,
            "max_depth": 0,
            "heuristic_time": 0.0,
            "unsuccessful_states": 0
        }
    
    stats["recursive_calls"] += 1

    # Stop if all queens have already been placed
    queens = sum(row.count(1) for row in agent.queen_grid)
    stats["max_depth"] = max(stats["max_depth"], queens)
    
    # Check whether a valid solution has been found
    if env.is_solved():
        return True

    if queens == agent.num_regions:
        stats["unsuccessful_states"] += 1
        return False

    # Select an unoccupied row with the fewest
    # currently feasible candidate cells
    _, candidates = select_next_row(agent)

    if not candidates:
        stats["unsuccessful_states"]+=1
        return False

    scored_candidates   =  []

    for r, c in candidates:
        stats["candidate_evaluations"]+=1
        
        start = time.perf_counter()
        scores = heuristic(agent, r, c, mode)
        stats["heuristic_time"]+=time.perf_counter() - start
        
        scored_candidates.append((scores, (r, c)))

    # Explore promising placements first
    scored_candidates.sort(
        key=lambda item: candidate_sort_key(item[0], mode),
        reverse=True
    )

    for scores, (r, c) in scored_candidates:

        # Knowledge may have changed since candidates
        # were generated, so check safety again
        if not agent.is_safe(r, c) or not scores.get("is_completable", True):
            continue

        # Execute placement and receive observations
        env.place_queen(r, c)
        notify_step("place", r, c)

        # Check whether a completion is still possible
        if has_feasible_completion(agent):

            # Recursively continue searching
            if solve_puzzle(agent, env, mode, stats, on_step):
                return True
            else:
                stats["branches_failed"] += 1

        else:
            stats["branches_pruned"] +=1

        # Dead end: reverse the previous placement
        env.remove_queen(r, c)
        notify_step("remove", r, c)

    # All candidates have been exhausted
    stats["unsuccessful_states"] += 1   
    return False

def is_safe_with_state(
    N: int,
    queen_grid: list[list[int]],
    observed_regions: list[list[int]],
    r: int,
    c: int,
) -> bool:
    
    """Check a candidate against an explicit simulated queen grid and view.
    Returns True if the candidate is safe, False otherwise.
    """
    if not (0 <= r < N and 0 <= c < N):
        return False
    if queen_grid[r][c] == 1 or 1 in queen_grid[r]:
        return False
    if any(queen_grid[row][c] == 1 for row in range(N)):
        return False

    for nr in range(max(0, r - 1), min(N, r + 2)):
        for nc in range(max(0, c - 1), min(N, c + 2)):
            if queen_grid[nr][nc] == 1:
                return False

    target_region = observed_regions[r][c]
    if target_region != SolverAgent.UNKNOWN:
        for qr in range(N):
            for qc in range(N):
                if (
                    queen_grid[qr][qc] == 1
                    and observed_regions[qr][qc] == target_region
                ):
                    return False

    return True

def evaluate_safety(
    agent: SolverAgent,
    r: int,
    c: int,
) -> tuple[int, int, list[int], bool]:
    
    """
    Simulate placing a queen at (r, c) and evaluate the remaining feasible placements for all unoccupied rows.

    Only the agent's currently observed regions are used. Regions revealed by this
    hypothetical placement are unknown until the real placement is made.

    Return:
        total_feasible: Total feasible placements across remaining rows.
        min_feasible: Min feasible placements in any remaining row
        feasible_counts: num of feasible placements per remaining row
        is_completable: Whether a feasible completion exists for the remaining rows
    """

    trial_queen_grid = [row[:] for row in agent.queen_grid]
    trial_queen_grid[r][c] = 1
    trial_observed = [row[:] for row in agent.observed_regions]

    is_completable = has_feasible_completion_with_state(agent.N, trial_queen_grid, trial_observed)

    feasible_counts = []

    for row in range(agent.N):
        if 1 in trial_queen_grid[row]:
            continue

        count = sum(
            1 for col in range(agent.N)
            if is_safe_with_state(
                agent.N,
                trial_queen_grid,
                trial_observed,
                row,
                col,
            )
        )

        feasible_counts.append(count)

    total_feasible = sum(feasible_counts)
    min_feasible = min(feasible_counts, default=0)

    return total_feasible, min_feasible, feasible_counts, is_completable

def evaluate_information_usefulness(agent: SolverAgent, r: int, c: int) -> float:
    """
    Estimate how much newly revealed information could reduce remaining row and
    column domains, using only the agent's currently known board state.

    Returns an estimate of the information gained by revealing a cell.
    """
    
    #calculates the number of newly revealed cells in the 3x3 neighborhood of (r, c)
    newly_visible = [
        (nr, nc)
        for nr in range(max(0, r - 1), min(agent.N, r + 2))
        for nc in range(max(0, c - 1), min(agent.N, c + 2))
        if not agent.visible_regions[nr][nc]
    ]

    #if there are no newly revealed cells, then information gained is 0.0
    if not newly_visible:
        return 0.0

    #get the remaining rows that do not have a queen placed yet
    remaining_rows = [
        row for row in range(agent.N)
        if 1 not in agent.queen_grid[row]
    ]

    #calculate the number of safe placements in each remaining row and column
    row_domain_sizes = {
        row: sum(
            1 for column in range(agent.N)
            if agent.is_safe(row, column)
        )
        for row in remaining_rows
    }
    column_domain_sizes = {
        column: sum(
            1 for row in remaining_rows
            if agent.is_safe(row, column)
        )
        for column in range(agent.N)
    }

    #if there are no remaining rows, then the information gained is the number of newly revealed cells divided by 9 because the maximum number of newly revealed cells is 9 (the 3x3 neighborhood)
    if not remaining_rows:
        return len(newly_visible) / 9

    #calculate the pressure from each newly visible cell, which is a measure of how much the newly revealed information reduces the remaining row and column domains
    pressure_total = 0.0

    #calculate the pressure from each newly visible cell
    for nr, nc in newly_visible:
        row_slack = row_domain_sizes.get(nr, 0) / agent.N
        column_slack = column_domain_sizes[nc] / len(remaining_rows)
        geometric_slack = (row_slack * column_slack) ** 0.5
        pressure_total += 1.0 - geometric_slack

    #return the average pressure across the newly revealed cells, normalized by 9 (the maximum number of newly revealed cells)
    return pressure_total / 9

def heuristic(agent: SolverAgent, r: int, c: int, mode: str = "combined") -> dict:
    """
    Evaluate a candidate using only currently known observations.
    """

    info_gained = 0
    feasible_counts = []
    min_feasible = 0
    average_future_options = 0.0
    is_completable = True

    if mode in ("information", "combined"):
        info_gained = evaluate_information_usefulness(agent, r, c)

    if mode in ("safety", "combined"):

        total_feasible, min_feasible, feasible_counts, is_completable = evaluate_safety(agent, r, c)
        remaining_rows = len(feasible_counts)
        average_future_options = (
            total_feasible / remaining_rows if remaining_rows else 0.0
        )

    return{
        "information_gained": info_gained,
        "minimum_future_options": min_feasible,
        "average_future_options": average_future_options,
        "is_completable": is_completable
    }  
        

