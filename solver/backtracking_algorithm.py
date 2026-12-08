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

def has_feasible_completion(
    N: int,
    queen_grid: list[list[int]],
    observed_regions: list[list[int]],
) -> bool:
    """
    Checks whether remaining rows can be assigned distinct safe columns for a given state.
    Also used to prune branches in the backtracking search.
    Returns True if a feasible completion exists, False otherwise.
    """
    regions = [observed_regions[r][c] for r in range(N) for c in range(N) if queen_grid[r][c] == 1 and observed_regions[r][c] != SolverAgent.UNKNOWN]
    if len(regions) != len(set(regions)):
        return False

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
            scores.get("average_future_options", 0.0),
        )

    # In "safety" mode, prioritize candidates that maintain a feasible completion
    if mode == "safety":
        return (
            scores["is_completable"],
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
    on_trace: Callable[[dict], None] | None = None,
    _trace_context: dict | None = None,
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

    #for the trace report 
    def report_trace(event: str, **details) -> None:
        if on_trace is not None:
            on_trace({
                "event": event,
                "node_id": node_id,
                "depth": sum(row.count(1) for row in agent.queen_grid),
                "queen_grid": [row[:] for row in agent.queen_grid],
                "observed_regions": [row[:] for row in agent.observed_regions],
                **details,
            })

    node_id = None
    if on_trace is not None:
        if _trace_context is None:
            _trace_context = {"next_node_id": 0}
        node_id = _trace_context["next_node_id"]
        _trace_context["next_node_id"] += 1

    #stats dictionary
    if stats is None:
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
    
    stats["recursive_calls"] += 1

    # Stop if all queens have already been placed
    queens = sum(row.count(1) for row in agent.queen_grid)
    stats["max_depth"] = max(stats["max_depth"], queens)
    
    # Check whether a valid solution has been found
    if env.is_solved():
        report_trace("terminal", outcome="solved")
        return True

    if queens == agent.num_regions:
        stats["unsuccessful_states"] += 1
        report_trace("terminal", outcome="all_queens_placed_but_invalid")
        return False

    # Select an unoccupied row with the fewest
    # currently feasible candidate cells
    selected_row, candidates = select_next_row(agent)

    if not candidates:
        stats["unsuccessful_states"]+=1
        report_trace("decision", selected_row=selected_row, candidates=[], outcome="dead_end")
        return False

    scored_candidates   =  []

    for r, c in candidates:
        stats["candidate_evaluations"]+=1
        
        start = time.perf_counter()
        
        #calculate scores for the candidate based on the selected heuristic mode
        scores = heuristic(agent, r, c, mode)
        
        stats["heuristic_time"]+=time.perf_counter() - start
        
        scored_candidates.append((scores, (r, c)))

    #Explore promising placements first
    scored_candidates.sort(
        key=lambda item: candidate_sort_key(item[0], mode),
        reverse=True
    )

    report_trace(
        "decision",
        selected_row=selected_row,
        candidates=[
            {
                "rank": rank,
                "cell": [r, c],
                "scores": scores.copy(),
                "sort_key": list(candidate_sort_key(scores, mode)),
            }
            for rank, (scores, (r, c)) in enumerate(scored_candidates, start=1)
        ],
    )

    for rank, (scores, (r, c)) in enumerate(scored_candidates, start=1):

        # Knowledge may have changed since candidates
        # were generated, so check safety again
        if not agent.is_safe(r, c):
            report_trace("candidate_result", rank=rank, cell=[r, c], outcome="skipped_no_longer_safe")
            continue
        if not scores.get("is_completable", True):
            stats["candidates_skipped_predicted_infeasible"] += 1
            report_trace("candidate_result", rank=rank, cell=[r, c], outcome="skipped_predicted_infeasible")
            continue

        # Execute placement and receive observations
        env.place_queen(r, c)
        notify_step("place", r, c)
        placed_board = [row[:] for row in agent.queen_grid]
        placed_observations = [row[:] for row in agent.observed_regions]

        # Check whether a completion is still possible
        feasible = has_feasible_completion(
            agent.N,
            agent.queen_grid,
            agent.observed_regions,
        )
        if feasible:

            # Recursively continue searching
            child_node_id = (
                _trace_context["next_node_id"] if _trace_context is not None else None
            )
            if solve_puzzle(
                agent,
                env,
                mode,
                stats,
                on_step,
                on_trace,
                _trace_context,
            ):
                report_trace(
                    "candidate_result",
                    rank=rank,
                    cell=[r, c],
                    outcome="solved",
                    feasible_after_placement=True,
                    child_node_id=child_node_id,
                    post_placement_queen_grid=placed_board,
                    post_placement_observed_regions=placed_observations,
                )
                return True
            else:
                stats["branches_failed"] += 1
                outcome = "subtree_failed"

        else:
            stats["branches_pruned"] +=1
            outcome = "pruned_no_feasible_completion"

        # Dead end: reverse the previous placement
        env.remove_queen(r, c)
        notify_step("remove", r, c)
        report_trace(
            "candidate_result",
            rank=rank,
            cell=[r, c],
            outcome=outcome,
            feasible_after_placement=feasible,
            child_node_id=child_node_id if feasible else None,
            post_placement_queen_grid=placed_board,
            post_placement_observed_regions=placed_observations,
        )

    # All candidates have been exhausted
    stats["unsuccessful_states"] += 1   
    report_trace("terminal", outcome="all_candidates_exhausted")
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
        feasible_counts: num of feasible placements per remaining row
        is_completable: Whether a feasible completion exists for the remaining rows
    """

    trial_queen_grid = [row[:] for row in agent.queen_grid]
    trial_queen_grid[r][c] = 1
    trial_observed = [row[:] for row in agent.observed_regions]

    is_completable = has_feasible_completion(
        agent.N,
        trial_queen_grid,
        trial_observed,
    )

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

    return total_feasible, feasible_counts, is_completable

def heuristic(agent: SolverAgent, r: int, c: int, mode: str = "combined") -> dict:
    """
    Evaluate a candidate using only currently known observations.
    Return a dictionary of scores for the candidate, which can be used to prioritize candidates in the backtracking search.
    information_gained: The number of new regions revealed by placing a queen at (r, c).
    average_future_options: The average number of feasible placements for the remaining rows after placing a queen at (r, c).
    is_completable: Whether a feasible completion exists for the remaining rows after placing a queen at (r, c).
    """

    feasible_counts = []
    average_future_options = 0.0
    is_completable = True

    if mode in ("safety", "combined"):

        total_feasible, feasible_counts, is_completable = evaluate_safety(agent, r, c)
        remaining_rows = len(feasible_counts)
        average_future_options = (
            total_feasible / remaining_rows if remaining_rows else 0.0
        )

    return{
        "information_gained": agent.information_gained_count(r, c) / 9,
        "average_future_options": average_future_options,
        "is_completable": is_completable
    }  
        

