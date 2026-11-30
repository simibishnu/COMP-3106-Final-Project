import heapq
import copy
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
    Check if there is a feasible completion of the puzzle given the current state.
    This function checks if there are enough safe positions left to place the remaining queens.
    """
    for r in range(agent.N):
        if 1 in agent.queen_grid[r]:
            continue
        if not any(agent.is_safe(r,c) for c in range(agent.N)):
            return False

    return True

def solve_puzzle(
    agent: SolverAgent,
    env: PuzzleEnvironment,
    mode="combined",
    alpha=0.5,
    stats=None,
    on_step: Callable[[str, tuple[int, int], list[list[int]]], None] | None = None,
):

    def notify_step(action, r, c):
        if on_step is not None:
            board = [row[:] for row in agent.queen_grid]
            metrics = agent.get_metrics()
            on_step(action, (r, c), board, metrics["total_placements"], metrics["total_removals"])

    if stats is None:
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
    row, candidates = select_next_row(agent)

    if not candidates:
        stats["dead_ends"]+=1
        stats["unsuccessful_states"]+=1
        return False

    scored_candidates   =  []

    for r, c in candidates:
        stats["candidate_evaluations"]+=1
        
        start = time.perf_counter()
        scores = heuristic(agent, env, r, c, mode, alpha)
        stats["heuristic_time"]+=time.perf_counter() - start
        
        scored_candidates.append((scores, (r, c)))

    # Explore promising placements first
    scored_candidates.sort(
        key=lambda  item: 
        item[0]["combined"]
        if mode == "combined"
        else item[0]["safety"]
        if mode == "safety"
        else item[0]["information_gained"],
        reverse=True
    )

    for scores, (r, c) in scored_candidates:

        # Knowledge may have changed since candidates
        # were generated, so check safety again
        if not agent.is_safe(r, c):
            continue

        stats["attempted_scores"].append(scores.copy())

        # Execute placement and receive observations
        env.place_queen(r, c)
        notify_step("place", r, c)

        # Check whether a completion is still possible
        if has_feasible_completion(agent):

            # Recursively continue searching
            if solve_puzzle(agent, env, mode, alpha, stats, on_step):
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

def evaluate_safety(agent: SolverAgent, env: PuzzleEnvironment, r: int, c: int) -> tuple[int, int, list[int]]:
    """
    Simulate placing a queen at (r, c) and evaluate the remaining feasible placements for all unoccupied rows.

    Return:
        total_feasible: Total feasible placements across remaining rows.
        min_feasible: Min feasible placements in any remaining row
        feasible_counts: num of feasible placements per remaining row
    """

    trial_agent = copy.deepcopy(agent)
    trial_agent.place_queen(r, c)

    observed = env.solution.get_observed_regions(
        trial_agent.visible_regions
    )
    trial_agent.update_observed_regions(observed)

    feasible_counts = []

    for row in range(trial_agent.N):
        if 1 in trial_agent.queen_grid[row]:
            continue

        count = sum(
            1 for col in range(trial_agent.N)
            if trial_agent.is_safe(row, col)
        )

        feasible_counts.append(count)

    total_feasible = sum(feasible_counts)
    min_feasible = min(feasible_counts, default=0)

    return total_feasible, min_feasible, feasible_counts

def heuristic(agent, env, r, c, mode, alpha):
    """
    Evaluate a potential queen placement using information gained, safety, or a combination of both
    Return info_score if information only
    Return safety_score if safety only
    Return alpha*info_score + (1-alpha)*safety_score if combination of both

    alpha is a weight that controls the importance of information gain
    """

    info_score = 0
    safety_score = 0

    if(mode in ("information", "combined")):
        info = agent.information_gained_count(r, c)
        info_score = info / 9 # normalize by the max number of cells that can be revealed by a queen placement

    if(mode in ("safety", "combined")):

        total_feasible, min_feasible, feasible_counts = evaluate_safety(agent, env, r, c)
        remaining_rows = len(feasible_counts)

        if remaining_rows == 0:
            safety_score = 1.0

        else:
            #normalize 
            total_feasible_score = total_feasible / (remaining_rows * agent.N)
            min_feasible_score = min_feasible / (agent.N)
            safety_score = (total_feasible_score + min_feasible_score) / 2

    if mode == "information":
        final_score = info_score
    elif mode == "safety":
        final_score = safety_score
    else:
        final_score = alpha*info_score + (1-alpha)*safety_score

    return{
        "information_gained": info_score,
        "safety": safety_score,
        "combined": final_score
    }  
        

