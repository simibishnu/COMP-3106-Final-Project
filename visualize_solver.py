import argparse
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageTk
import tkinter as tk

from env.env import PuzzleEnvironment, PuzzleSolution, SolverAgent
from parser.parser import load_puzzle
from solver.backtracking_algorithm import solve_puzzle

"""

Shows a visulization of the solver agent solving a specified puzzle. Requires a puzzle number, time delay, and heuristic mode to run.
By default, if no arguments are provided, then it will run puzzle 170 with the combined heuristic and a delay of 0.25.

"""

PROJECT_ROOT = Path(__file__).resolve().parent
QUEEN_PATH = PROJECT_ROOT / "queenimg.png"


def find_cell_bounds(image, board_size):
    pixels = image.load()

    def find_grid_lines(vertical):
        length = image.width if vertical else image.height
        span = image.height if vertical else image.width
        groups = []
        current_group = []

        for index in range(length):
            dark_pixels = sum(
                max(pixels[index, offset] if vertical else pixels[offset, index]) < 40
                for offset in range(span)
            )
            if dark_pixels > span * 0.8:
                current_group.append(index)
            elif current_group:
                groups.append((current_group[0], current_group[-1]))
                current_group = []

        if current_group:
            groups.append((current_group[0], current_group[-1]))

        if len(groups) != board_size + 1:
            raise ValueError(
                f"Expected {board_size + 1} grid lines in the puzzle image"
            )
        return groups

    vertical_lines = find_grid_lines(vertical=True)
    horizontal_lines = find_grid_lines(vertical=False)
    return [
        [
            (
                vertical_lines[col][1] + 1,
                horizontal_lines[row][1] + 1,
                vertical_lines[col + 1][0] - 1,
                horizontal_lines[row + 1][0] - 1,
            )
            for col in range(board_size)
        ]
        for row in range(board_size)
    ]


def create_agent_view(image, observed_regions, cell_bounds):
    view = image.copy()
    draw = ImageDraw.Draw(view)
    for row, regions in enumerate(observed_regions):
        for col, region in enumerate(regions):
            if region == SolverAgent.UNKNOWN:
                draw.rectangle(cell_bounds[row][col], fill="#ffffff")
    return view


class GameUIClosed(Exception):
    pass


class GameUI:
    def __init__(self, game_grid_path, puzzle_id, board_size, delay, heuristic_mode):
        self.root = tk.Tk()
        self.root.title(f"Visualization: Puzzle {puzzle_id} | Using {heuristic_mode} heuristic")
        self.delay = delay
        self.closed = False
        with Image.open(game_grid_path) as image:
            self.source_image = image.convert("RGB")
        if self.source_image.width != self.source_image.height:
            raise ValueError("Puzzle image must be square")
        self.cell_bounds = find_cell_bounds(self.source_image, board_size)
        self.cell_size = self.source_image.width / board_size
        self.queen_piece = self.createQueenPiece()
        unknown_regions = [
            [SolverAgent.UNKNOWN for _ in range(board_size)]
            for _ in range(board_size)
        ]
        self.agent_board = ImageTk.PhotoImage(
            create_agent_view(self.source_image, unknown_regions, self.cell_bounds)
        )

        self.canvas = tk.Canvas(
            self.root,
            width=self.source_image.width,
            height=self.source_image.height,
            highlightthickness=0,
        )

        self.canvas.pack()
        self.board_item = self.canvas.create_image(
            0, 0, anchor="nw", image=self.agent_board
        )
        self.status = tk.StringVar(
            value=f"Agent view: 0/{board_size * board_size} cells revealed"
        )
        tk.Label(self.root, textvariable=self.status, anchor="w").pack(
            fill="x", padx=8, pady=6
        )
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.update()

    def createQueenPiece(self):
        with Image.open(QUEEN_PATH) as image:
            queen_image = image.copy()
        queen_size = int(self.cell_size*0.7)
        queen_image.thumbnail((queen_size, queen_size), Image.Resampling.LANCZOS)

        return ImageTk.PhotoImage(queen_image)

    def close(self):
        self.closed = True
        self.root.destroy()

    def on_step(self, action, position, queen_grid, total_placements, total_removals, observed_regions):
        if self.closed:
            raise GameUIClosed

        agent_view = create_agent_view(
            self.source_image, observed_regions, self.cell_bounds
        )
        self.agent_board = ImageTk.PhotoImage(agent_view)
        self.canvas.itemconfigure(self.board_item, image=self.agent_board)

        self.canvas.delete("queens")
        for row, values in enumerate(queen_grid):
            for col, value in enumerate(values):
                if value:
                    center_x = (col + 0.5) * self.cell_size
                    center_y = (row + 0.5) * self.cell_size
                    self.canvas.create_image(
                        center_x,
                        center_y,
                        image=self.queen_piece,
                        tags="queens",
                    )
        
        row, col = position
        move = "Placed" if action == "place" else "Removed"
        count = sum(values.count(1) for values in queen_grid)
        revealed_count = sum(
            region != SolverAgent.UNKNOWN
            for regions in observed_regions
            for region in regions
        )
        
        self.status.set(
            f"{move} queen at row {row + 1}, column {col + 1} | {count} queen(s) on board | "
            f"{revealed_count}/{len(observed_regions) ** 2} cells revealed | "
            f"Total queen placements: {total_placements} | Total queen removals: {total_removals}"
        )
        self.root.update()
        self.wait_for_next_step()

    def wait_for_next_step(self):
        if self.closed:
            raise GameUIClosed

        delayed_time = time.monotonic() + self.delay
        while time.monotonic() < delayed_time:
            self.root.update()
            if self.closed:
                raise GameUIClosed
            remaining = delayed_time - time.monotonic()
            if remaining > 0:
                time.sleep(min(0.01, remaining))

    def show_result(self, solved, queen_grid, total_placements, total_removals, observed_regions):
        if self.closed:
            return
        
        result = "Solved" if solved else "No solution found."
        
        count = sum(values.count(1) for values in queen_grid)
        revealed_count = sum(
            region != SolverAgent.UNKNOWN
            for regions in observed_regions
            for region in regions
        )
        
        self.status.set(
            f"{result} | "
            f"{count} queen(s) on board | "
            f"{revealed_count}/{len(observed_regions) ** 2} cells revealed | "
            f"Total queen placements: {total_placements} | Total queen removals: {total_removals} | "
        )        
        
        self.root.update()

    def run(self):
        if not self.closed:
            self.root.mainloop()


def main():
    argument_parser = argparse.ArgumentParser(
        description="Search algorithm for PO-LQueens solver visualization."
    )
    argument_parser.add_argument("puzzle_id", nargs="?", type=int, default=170)
    argument_parser.add_argument("--delay", type=float, default=0.25)
    argument_parser.add_argument("--heuristic", type=str, default="combined")
    args = argument_parser.parse_args()

    if args.delay < 0:
        argument_parser.error("--delay must be zero or greater")

    if args.heuristic not in ("safety", "information", "combined"):
        argument_parser.error(
            "Not a valid solver mode."
        )

    puzzle_path = (
        PROJECT_ROOT / "puzzles" / "puzzle_text" / "problems" / f"{args.puzzle_id}.txt"
    )

    image_path = (
        PROJECT_ROOT / "puzzles" / "puzzle_image" / "problems" / f"{args.puzzle_id}.png"
    )

    if not puzzle_path.is_file() or not image_path.is_file():
        argument_parser.error(
            f"Puzzle {args.puzzle_id} needs both a text file and matching image."
        )

    puzzle_grid = load_puzzle(puzzle_path)
    board_size = len(puzzle_grid)
    if board_size == 0 or any(len(row) != board_size for row in puzzle_grid):
      argument_parser.error(
          "Puzzle grid is empty"
      )

    visualizer = GameUI(image_path, args.puzzle_id, board_size, args.delay, args.heuristic)
    solution = PuzzleSolution(puzzle_grid)
    agent = SolverAgent(solution.N, solution.num_regions)
    env = PuzzleEnvironment(solution, agent)

    solved = False
    start_time = time.perf_counter()

    def on_step(action, position, queen_grid, total_placements, total_removals):
        visualizer.on_step(
            action, position, queen_grid, total_placements, total_removals, agent.observed_regions
        )

    try:
        solved = solve_puzzle(
            agent,
            env,
            mode=args.heuristic,
            on_step=on_step,
        )
    except GameUIClosed:
        print("Game has ended; solving stopped.")
        return 0

    metrics = agent.get_metrics()

    if not visualizer.closed:
        board = [row[:] for row in agent.queen_grid]
        visualizer.show_result(
            solved,
            board,
            metrics["total_placements"],
            metrics["total_removals"],
            agent.observed_regions
        )
        visualizer.run()
    
    return 0 if solved else 1

if __name__ == "__main__":
    raise SystemExit(main())                      
