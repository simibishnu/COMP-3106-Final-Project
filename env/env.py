class PuzzleSolution:
    """
    Stores the full region layout and validates completed queen placements.
    """

    def __init__(self, true_regions: list[list[int]]):
        """Copy the region layout and count its distinct regions."""
        self.N = len(true_regions)
        self.true_regions = [row[:] for row in true_regions]
        self.num_regions = len({cell for row in true_regions for cell in row})

    def is_solved(self, queen_grid: list[list[int]]) -> bool:
        """Check whether the queen placements satisfy all puzzle constraints."""
        queens_pos = [
            (r, c)
            for r in range(self.N)
            for c in range(self.N)
            if queen_grid[r][c] == 1
        ]

        if len(queens_pos) != self.num_regions:
            return False

        rows = {r for r, _ in queens_pos}
        cols = {c for _, c in queens_pos}
        regions = {self.true_regions[r][c] for r, c in queens_pos}

        if (
            len(rows) != self.num_regions
            or len(cols) != self.num_regions
            or len(regions) != self.num_regions
        ):
            return False

        for i in range(len(queens_pos)):
            for j in range(i + 1, len(queens_pos)):
                r1, c1 = queens_pos[i]
                r2, c2 = queens_pos[j]
                if abs(r1 - r2) <= 1 and abs(c1 - c2) <= 1:
                    return False

        return True

    def formatted_solution(self, queen_grid: list[list[int]]) -> list[list[str]]:
        """Render the full region layout with queen cells marked."""
        return [
            [
                f"Q{self.true_regions[r][c]}"
                if queen_grid[r][c] == 1
                else str(self.true_regions[r][c])
                for c in range(self.N)
            ]
            for r in range(self.N)
        ]

    def get_observed_regions(self,visible_regions: list[list[bool]]) -> list[list[int]]:
        """Return region labels only for cells marked visible."""
        if len(visible_regions) != self.N or any(
            len(row) != self.N for row in visible_regions
        ):
            raise ValueError("Visibility grid dimensions must match the puzzle")

        return [
            [
                self.true_regions[r][c] if visible_regions[r][c] else -1
                for c in range(self.N)
            ]
            for r in range(self.N)
        ]


class SolverAgent:
    """
    Tracks the agent's knowledge and actions on a puzzle.
    """

    UNKNOWN = -1

    def __init__(self, N: int, num_regions: int):
        """Initialize the agent's board view and target queen count."""
        self.N = N
        self.num_regions = num_regions
        self.observed_regions = [
            [self.UNKNOWN for _ in range(self.N)] for _ in range(self.N)
        ]
        self.visible_regions = [[False for _ in range(self.N)] for _ in range(self.N)]
        self.queen_grid = [[0 for _ in range(self.N)] for _ in range(self.N)]
        self.queen_placements = 0
        self.queen_removals = 0

    def get_observations(self) -> dict:
        """Return copies of the agent's current view and queen placements."""
        queens_placed_count = sum(row.count(1) for row in self.queen_grid)
        return {
            "N": self.N,
            "observed_regions": [row[:] for row in self.observed_regions],
            "num_queens_target": self.num_regions,
            "queens_placed": queens_placed_count,
            "queens_remaining": self.num_regions - queens_placed_count,
            "queen_grid": [row[:] for row in self.queen_grid],
            "visible_regions": [row[:] for row in self.visible_regions],
        }

    def place_queen(self, r: int, c: int) -> dict:
        """Place a queen and mark its surrounding cells as visible."""
        if not (0 <= r < self.N and 0 <= c < self.N):
            raise IndexError("Out of bounds")

        if self.queen_grid[r][c] == 0:
            self.queen_grid[r][c] = 1
            self.queen_placements += 1

        for nr in range(max(0, r - 1), min(self.N, r + 2)):
            for nc in range(max(0, c - 1), min(self.N, c + 2)):
                self.visible_regions[nr][nc] = True

        return self.get_observations()

    def update_observed_regions(self, observed_regions: list[list[int]]) -> None:
        """Replace the agent's region knowledge with a masked observation."""
        if len(observed_regions) != self.N or any(
            len(row) != self.N for row in observed_regions
        ):
            raise ValueError("Observation grid dimensions must match the agent view")
        self.observed_regions = [row[:] for row in observed_regions]

    def remove_queen(self, r: int, c: int) -> dict:
        """Remove a queen if present and return the updated observations."""
        if self.queen_grid[r][c] == 1:
            self.queen_grid[r][c] = 0
            self.queen_removals += 1
        return self.get_observations()

    def reset(self) -> dict:
        """Clear the board view, queen placements, and action metrics."""
        self.observed_regions = [
            [self.UNKNOWN for _ in range(self.N)] for _ in range(self.N)
        ]
        self.visible_regions = [[False for _ in range(self.N)] for _ in range(self.N)]
        self.queen_grid = [[0 for _ in range(self.N)] for _ in range(self.N)]
        self.queen_placements = 0
        self.queen_removals = 0
        return self.get_observations()

    def information_gained_count(self, r: int, c: int) -> int:
        """Count cells that placing a queen here would newly reveal."""
        return sum(
            not self.visible_regions[nr][nc]
            for nr in range(max(0, r - 1), min(self.N, r + 2))
            for nc in range(max(0, c - 1), min(self.N, c + 2))
        )

    def is_safe(self, r: int, c: int) -> bool:
        """Check a cell against known row, column, adjacency, and region rules."""
        if not (0 <= r < self.N and 0 <= c < self.N):
            raise IndexError("Out of bounds")

        if self.queen_grid[r][c] == 1:
            return False

        if 1 in self.queen_grid[r]:
            return False

        if any(self.queen_grid[nr][c] == 1 for nr in range(self.N)):
            return False

        for nr in range(max(0, r - 1), min(self.N, r + 2)):
            for nc in range(max(0, c - 1), min(self.N, c + 2)):
                if self.queen_grid[nr][nc] == 1:
                    return False

        target_region = self.observed_regions[r][c]
        if target_region != self.UNKNOWN:
            for qr in range(self.N):
                for qc in range(self.N):
                    if (
                        self.queen_grid[qr][qc] == 1
                        and self.observed_regions[qr][qc] == target_region
                    ):
                        return False

        return True

    def is_solved(self) -> bool:
        """Check whether the agent's known placements satisfy the puzzle rules."""
        queens_pos = [
            (r, c)
            for r in range(self.N)
            for c in range(self.N)
            if self.queen_grid[r][c] == 1
        ]
        if len(queens_pos) != self.num_regions:
            return False

        if any(self.observed_regions[r][c] == self.UNKNOWN for r, c in queens_pos):
            return False

        rows = {r for r, _ in queens_pos}
        cols = {c for _, c in queens_pos}
        regions = {self.observed_regions[r][c] for r, c in queens_pos}
        if (
            len(rows) != self.num_regions
            or len(cols) != self.num_regions
            or len(regions) != self.num_regions
        ):
            return False

        for i in range(len(queens_pos)):
            for j in range(i + 1, len(queens_pos)):
                r1, c1 = queens_pos[i]
                r2, c2 = queens_pos[j]
                if abs(r1 - r2) <= 1 and abs(c1 - c2) <= 1:
                    return False
        return True

    def get_metrics(self) -> dict:
        """Return queen placement, removal, and total action counts."""
        return {
            "total_placements": self.queen_placements,
            "total_removals": self.queen_removals,
            "total_moves": self.queen_placements + self.queen_removals,
        }

    def print_observed_grid(self) -> None:
        """Print the observed regions with queens marked on the grid."""
        display_grid = [
            [
                f"Q{self.observed_regions[r][c]}"
                if self.queen_grid[r][c] == 1
                else str(self.observed_regions[r][c])
                for c in range(self.N)
            ]
            for r in range(self.N)
        ]
        cell_width = max(
            (len(cell) for row in display_grid for cell in row),
            default=1,
        )

        for row in display_grid:
            print(" ".join(cell.rjust(cell_width) for cell in row))

class PuzzleEnvironment:
    """
    Combines the puzzle solution and agent to simulate actions/observations in the environment.
    """
    def __init__(self, solution, agent):
        self.solution = solution
        self.agent = agent

    def place_queen(self, r, c):
        # Agent updates its queen grid and visibility
        observations = self.agent.place_queen(r, c)

        # Environment obtains the newly visible region information
        visible_regions = self.solution.get_observed_regions(
            observations["visible_regions"]
        )

        # Agent receives the information
        self.agent.update_observed_regions(visible_regions)

        return self.agent.get_observations()

    def remove_queen(self, r, c):
        # Removing a queen changes the board,
        # but should not remove previously discovered information.
        return self.agent.remove_queen(r, c)

    def is_solved(self):
        return self.solution.is_solved(self.agent.queen_grid)