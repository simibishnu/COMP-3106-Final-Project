import argparse
import base64
import html
import json
from pathlib import Path

from PIL import Image

from compare_traces import find_divergences


PROJECT_ROOT = Path(__file__).resolve().parent


def read_events(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as trace_file:
        return [json.loads(line) for line in trace_file]


def find_node_events(events: list[dict], node_id: int) -> list[dict]:
    return [
        event
        for event in events
        if event.get("node_id") == node_id
    ]


def candidate_results(events: list[dict]) -> dict[int, str]:
    return {
        event["rank"]: event["outcome"]
        for event in events
        if event["event"] == "candidate_result"
    }


def find_cell_bounds(image: Image.Image, board_size: int) -> list[list[tuple[int, int, int, int]]]:
    pixels = image.load()

    def find_grid_lines(vertical: bool) -> list[tuple[int, int]]:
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
            raise ValueError(f"Expected {board_size + 1} grid lines in puzzle image")
        return groups

    vertical_lines = find_grid_lines(vertical=True)
    horizontal_lines = find_grid_lines(vertical=False)
    return [
        [
            (
                vertical_lines[column][1] + 1,
                horizontal_lines[row][1] + 1,
                vertical_lines[column + 1][0] - 1,
                horizontal_lines[row + 1][0] - 1,
            )
            for column in range(board_size)
        ]
        for row in range(board_size)
    ]


def render_candidate_table(
    mode: str,
    decision: dict,
    results: dict[int, str],
) -> str:
    rows = []
    for candidate in decision["candidates"]:
        cell = candidate["cell"]
        rows.append(
            "<tr>"
            f"<td>({cell[0] + 1}, {cell[1] + 1})</td>"
            f"<td>{candidate['rank']}</td>"
            f"<td><code>{html.escape(json.dumps(candidate['sort_key']))}</code></td>"
            f"<td><code>{html.escape(json.dumps(candidate['scores'], sort_keys=True))}</code></td>"
            f"<td>{html.escape(results.get(candidate['rank'], 'not tried'))}</td>"
            "</tr>"
        )

    return (
        f"<section><h2>{html.escape(mode.title())} ranking</h2>"
        "<div class='table-wrap'><table>"
        "<thead><tr><th>Cell (row, col)</th><th>Rank</th>"
        "<th>Sort key</th><th>Scores</th><th>Outcome</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div></section>"
    )


def render_board(
    queen_grid: list[list[int]],
    observed_regions: list[list[int]],
    ranked_candidates: dict[str, dict[tuple[int, int], int]],
    board_image_path: Path,
    queen_image_path: Path,
) -> str:
    with Image.open(board_image_path) as board_image:
        board_image = board_image.convert("RGB")
        if board_image.width != board_image.height:
            raise ValueError("Puzzle board image must be square")
        cell_bounds = find_cell_bounds(board_image, len(queen_grid))
        board_width, board_height = board_image.size
        board_data = base64.b64encode(board_image_path.read_bytes()).decode("ascii")

    queen_data = base64.b64encode(queen_image_path.read_bytes()).decode("ascii")
    overlays = []
    for row_index, row in enumerate(queen_grid):
        for column_index, queen in enumerate(row):
            x1, y1, x2, y2 = cell_bounds[row_index][column_index]
            badges = []
            for label, ranks in ranked_candidates.items():
                rank = ranks.get((row_index, column_index))
                if rank is not None:
                    mode_key = label.lower()
                    short_label = {
                        "information": "I",
                        "combined": "C",
                        "safety": "S",
                    }.get(mode_key, label[:1].upper())
                    badges.append(
                        f"<span class='badge {html.escape(mode_key)}' "
                        f"title='{html.escape(label)} rank {rank}'>"
                        f"{short_label}#{rank}</span>"
                    )
            unknown_class = (
                "unknown"
                if observed_regions[row_index][column_index] == -1
                else ""
            )
            queen_overlay = (
                f"<img class='queen-piece' src='data:image/png;base64,{queen_data}' "
                "alt='Placed queen'>"
                if queen
                else ""
            )
            overlays.append(
                f"<div class='cell-overlay {unknown_class}' "
                f"style='left:{x1 / board_width * 100:.5f}%;"
                f"top:{y1 / board_height * 100:.5f}%;"
                f"width:{(x2 - x1) / board_width * 100:.5f}%;"
                f"height:{(y2 - y1) / board_height * 100:.5f}%'>"
                f"{queen_overlay}<div class='badges'>{''.join(badges)}</div></div>"
            )
    return (
        f"<div class='board' style='aspect-ratio:{board_width}/{board_height}'>"
        f"<img class='board-image' src='data:image/png;base64,{board_data}' "
        "alt='Puzzle board'>"
        f"{''.join(overlays)}</div>"
    )


def create_report(
    first_path: Path,
    second_path: Path,
    output_path: Path,
    divergence_number: int = 1,
) -> Path:
    divergences = find_divergences(first_path, second_path)
    if not divergences:
        raise ValueError("The traces have no shared decision state with different rankings.")
    if not 1 <= divergence_number <= len(divergences):
        raise ValueError(
            f"divergence_number must be between 1 and {len(divergences)}"
        )
    divergence = divergences[divergence_number - 1]

    first_events = read_events(first_path)
    second_events = read_events(second_path)
    first_node = divergence["first_trace"]["node_id"]
    second_node = divergence["second_trace"]["node_id"]
    first_node_events = find_node_events(first_events, first_node)
    second_node_events = find_node_events(second_events, second_node)
    first_decision = next(event for event in first_node_events if event["event"] == "decision")
    second_decision = next(event for event in second_node_events if event["event"] == "decision")
    first_mode = first_events[0]["mode"]
    second_mode = second_events[0]["mode"]
    puzzle_id = first_events[0]["puzzle"]
    if second_events[0]["puzzle"] != puzzle_id:
        raise ValueError("Trace files must be for the same puzzle")
    board_image_path = (
        PROJECT_ROOT / "puzzles" / "puzzle_image" / "problems" / f"{puzzle_id}.png"
    )
    queen_image_path = PROJECT_ROOT / "queenimg.png"
    if not board_image_path.is_file():
        raise FileNotFoundError(f"Puzzle board image not found: {board_image_path}")
    if not queen_image_path.is_file():
        raise FileNotFoundError(f"Queen piece image not found: {queen_image_path}")

    ranked_candidates = {
        first_mode: {
            tuple(item["cell"]): item["rank"]
            for item in first_decision["candidates"]
        },
        second_mode: {
            tuple(item["cell"]): item["rank"]
            for item in second_decision["candidates"]
        },
    }
    board = render_board(
        divergence["state"]["queen_grid"],
        divergence["state"]["observed_regions"],
        ranked_candidates,
        board_image_path,
        queen_image_path,
    )
    first_table = render_candidate_table(
        first_mode,
        first_decision,
        candidate_results(first_node_events),
    )
    second_table = render_candidate_table(
        second_mode,
        second_decision,
        candidate_results(second_node_events),
    )
    first_order = " → ".join(
        f"({row + 1}, {column + 1})"
        for row, column in divergence["first_trace"]["candidate_order"]
    )
    second_order = " → ".join(
        f"({row + 1}, {column + 1})"
        for row, column in divergence["second_trace"]["candidate_order"]
    )
    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Heuristic trace comparison</title>
<style>
body {{ font: 15px/1.45 system-ui, sans-serif; margin: 24px auto; max-width: 1200px; padding: 0 16px; color: #202124; }}
h1, h2 {{ line-height: 1.2; }}
.summary, .panel {{ background: #f5f7fa; border: 1px solid #d8dee8; border-radius: 8px; padding: 14px; margin: 14px 0; }}
.board {{ position: relative; width: min(85vw, 760px); margin: 12px 0 24px; }}
.board-image {{ display: block; width: 100%; height: 100%; }}
.cell-overlay {{ position: absolute; display: flex; align-items: center; justify-content: center; }}
.cell-overlay.unknown {{ background: #fff; }}
.queen-piece {{ width: 68%; height: 68%; object-fit: contain; }}
.badges {{ position: absolute; left: 2px; right: 2px; bottom: 1px; display: flex; justify-content: center; flex-wrap: wrap; }}
.badge {{ border-radius: 4px; display: inline-block; font-size: 10px; font-weight: 700; margin: 1px; padding: 2px 4px; }}
.badge.information {{ background: #d7eaff; }}
.badge.combined {{ background: #ffe3b3; }}
.badge.safety {{ background: #d8f0d2; }}
.tables {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }}
.table-wrap {{ overflow-x: auto; }}
table:not(.board) {{ border-collapse: collapse; width: 100%; }}
th, td {{ border-bottom: 1px solid #d8dee8; padding: 7px; text-align: left; vertical-align: top; }}
th {{ background: #f5f7fa; }}
code {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
</style>
</head>
<body>
<h1>Heuristic ranking difference</h1>
<div class="summary">
<div><strong>First trace:</strong> {html.escape(str(first_path))} ({html.escape(first_mode)})</div>
<div><strong>Second trace:</strong> {html.escape(str(second_path))} ({html.escape(second_mode)})</div>
<div><strong>Decision depth:</strong> {divergence['state']['depth']}</div>
<div><strong>Divergence:</strong> {divergence_number} of {len(divergences)}</div>
<div><strong>Selected row:</strong> {divergence['state']['selected_row'] + 1}</div>
<div><strong>First candidate orders:</strong></div>
<div>{html.escape(first_mode)}: {html.escape(first_order)}</div>
<div>{html.escape(second_mode)}: {html.escape(second_order)}</div>
</div>
<h2>Shared observed board state</h2>
<p>The crowns represent the positions of the queens on the board. The white cells represent the cells that are not known to the solver.
Candidate badges show each mode’s rank for that cell: I = information, C = combined,
S = safety.</p>
{board}
<div class="tables">{first_table}{second_table}</div>
</body>
</html>
"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(document, encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create an HTML view of the first shared state with different heuristic rankings."
    )
    parser.add_argument("first_trace", type=Path)
    parser.add_argument("second_trace", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--divergence",
        type=int,
        default=1,
        help="1-based shared state with different candidate rankings (default: 1)",
    )
    args = parser.parse_args()

    output_path = create_report(
        args.first_trace,
        args.second_trace,
        args.output,
        args.divergence,
    )
    print(output_path)


if __name__ == "__main__":
    main()
