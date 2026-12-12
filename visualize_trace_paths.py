import argparse
import base64
import html
import json
from pathlib import Path

from compare_traces import find_divergences

"""
Creates a full-path HTML report using the traces created by trace_heuristics. Needs the path to two traces created by trace_heuristics.
"""

PROJECT_ROOT = Path(__file__).resolve().parent


def read_events(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as trace_file:
        return [json.loads(line) for line in trace_file]


def render_mini_board(
    decision: dict,
    board_size: int,
    ranked_modes: dict[tuple[int, int], dict[str, int]],
) -> str:
    cells = []
    for row_index, row in enumerate(decision["queen_grid"]):
        for column_index, queen in enumerate(row):
            region = decision["observed_regions"][row_index][column_index]
            state_class = "unknown" if region == -1 else "known"
            region_text = "?" if region == -1 else str(region)
            rank_labels = []
            for mode, rank in ranked_modes.get((row_index, column_index), {}).items():
                short = {"information": "I", "combined": "C", "safety": "S"}.get(
                    mode, mode[:1].upper()
                )
                rank_labels.append(
                    f"<span class='rank {html.escape(mode)}' "
                    f"title='{html.escape(mode)} rank {rank}'>{short}#{rank}</span>"
                )
            queen_image = "<span class='queen-piece' aria-label='Queen'></span>" if queen else ""
            cells.append(
                f"<div class='mini-cell {state_class}'>"
                f"<span class='region'>{html.escape(region_text)}</span>"
                f"{queen_image}"
                f"<span class='ranks'>{''.join(rank_labels)}</span>"
                "</div>"
            )
    return (
        f"<div class='mini-board' style='grid-template-columns:repeat({board_size},1fr)'>"
        f"{''.join(cells)}</div>"
    )


def render_node(
    node_id: int,
    decisions: dict[int, dict],
    results: dict[int, dict[int, dict]],
    terminals: dict[int, dict],
    mode: str,
    board_size: int,
    divergence_node_ids: set[int],
    visited: set[int] | None = None,
) -> str:
    if visited is None:
        visited = set()
    if node_id in visited:
        return "<p class='warning'>Repeated node reference omitted.</p>"
    visited.add(node_id)

    decision = decisions.get(node_id)
    if decision is None:
        terminal = terminals.get(node_id, {})
        outcome = terminal.get("outcome", "no decision record")
        return (
            f"<div class='terminal'><strong>Node {node_id}:</strong> "
            f"{html.escape(outcome)}</div>"
        )

    marker = " — shared-state ranking divergence" if node_id in divergence_node_ids else ""
    candidate_blocks = []
    for candidate in decision["candidates"]:
        rank = candidate["rank"]
        result = results.get(node_id, {}).get(rank, {})
        outcome = result.get("outcome", "not tried")
        cell = candidate["cell"]
        child_id = result.get("child_node_id")
        child = (
            render_node(
                child_id,
                decisions,
                results,
                terminals,
                mode,
                board_size,
                divergence_node_ids,
                visited,
            )
            if child_id is not None
            else ""
        )
        candidate_blocks.append(
            "<details class='candidate'>"
            "<summary>"
            f"Rank {rank}: cell ({cell[0] + 1}, {cell[1] + 1}) — "
            f"{html.escape(outcome)}"
            "</summary>"
            f"<p>Sort key: <code>{html.escape(json.dumps(candidate['sort_key']))}</code></p>"
            f"<p>Scores: <code>{html.escape(json.dumps(candidate['scores'], sort_keys=True))}</code></p>"
            f"{child}</details>"
        )

    board = render_mini_board(
        decision,
        board_size,
        {
            tuple(candidate["cell"]): {mode: candidate["rank"]}
            for candidate in decision["candidates"]
        },
    )
    return (
        f"<details class='node' id='{html.escape(mode)}-node-{node_id}'>"
        f"<summary>Node {node_id} — depth {decision['depth']}, "
        f"selected row {decision['selected_row'] + 1}{marker}</summary>"
        f"{board}<div class='candidate-list'>{''.join(candidate_blocks)}</div>"
        "</details>"
    )


def render_divergence_summary(divergences: list[dict], first_mode: str, second_mode: str) -> str:
    rows = []
    for divergence in divergences:
        first_id = divergence["first_trace"]["node_id"]
        second_id = divergence["second_trace"]["node_id"]
        first_order = " → ".join(
            f"({row + 1},{column + 1})"
            for row, column in divergence["first_trace"]["candidate_order"]
        )
        second_order = " → ".join(
            f"({row + 1},{column + 1})"
            for row, column in divergence["second_trace"]["candidate_order"]
        )
        rows.append(
            "<tr>"
            f"<td>{divergence['divergence_number']}</td>"
            f"<td>{divergence['state']['depth']}</td>"
            f"<td><a href='#{html.escape(first_mode)}-node-{first_id}'>{first_mode} node {first_id}</a></td>"
            f"<td>{html.escape(first_order)}</td>"
            f"<td><a href='#{html.escape(second_mode)}-node-{second_id}'>{second_mode} node {second_id}</a></td>"
            f"<td>{html.escape(second_order)}</td>"
            "</tr>"
        )
    return (
        "<div class='table-wrap'><table><thead><tr>"
        "<th>#</th><th>Depth</th><th>First node</th><th>First order</th>"
        "<th>Second node</th><th>Second order</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def create_path_report(first_path: Path, second_path: Path, output_path: Path) -> Path:
    first_events = read_events(first_path)
    second_events = read_events(second_path)
    if not first_events or not second_events:
        raise ValueError("Both trace files must contain events")
    if first_events[0]["puzzle"] != second_events[0]["puzzle"]:
        raise ValueError("Trace files must be for the same puzzle")

    first_mode = first_events[0]["mode"]
    second_mode = second_events[0]["mode"]
    puzzle_id = first_events[0]["puzzle"]
    divergences = find_divergences(first_path, second_path)
    first_decisions = {
        event["node_id"]: event
        for event in first_events
        if event["event"] == "decision"
    }
    second_decisions = {
        event["node_id"]: event
        for event in second_events
        if event["event"] == "decision"
    }

    def index_events(events: list[dict]) -> tuple[dict, dict]:
        candidate_events: dict[int, dict[int, dict]] = {}
        terminal_events = {}
        for event in events:
            if event["event"] == "candidate_result":
                candidate_events.setdefault(event["node_id"], {})[event["rank"]] = event
            elif event["event"] == "terminal":
                terminal_events[event["node_id"]] = event
        return candidate_events, terminal_events

    first_results, first_terminals = index_events(first_events)
    second_results, second_terminals = index_events(second_events)
    first_node_ids = {
        divergence["first_trace"]["node_id"] for divergence in divergences
    }
    second_node_ids = {
        divergence["second_trace"]["node_id"] for divergence in divergences
    }
    first_tree = render_node(
        0,
        first_decisions,
        first_results,
        first_terminals,
        first_mode,
        len(first_decisions[0]["queen_grid"]),
        first_node_ids,
    )
    second_tree = render_node(
        0,
        second_decisions,
        second_results,
        second_terminals,
        second_mode,
        len(second_decisions[0]["queen_grid"]),
        second_node_ids,
    )

    board_image_path = (
        PROJECT_ROOT / "puzzles" / "puzzle_image" / "problems" / f"{puzzle_id}.png"
    )
    queen_image_path = PROJECT_ROOT / "queenimg.png"
    if not board_image_path.is_file():
        raise FileNotFoundError(f"Puzzle board image not found: {board_image_path}")
    if not queen_image_path.is_file():
        raise FileNotFoundError(f"Queen piece image not found: {queen_image_path}")
    board_data = base64.b64encode(board_image_path.read_bytes()).decode("ascii")
    queen_data = base64.b64encode(queen_image_path.read_bytes()).decode("ascii")

    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Full heuristic path comparison</title>
<style>
body {{ font: 15px/1.45 system-ui,sans-serif; margin: 24px auto; max-width: 1400px; padding: 0 16px; color: #202124; }}
h1,h2 {{ line-height: 1.2; }}
.summary {{ background: #f5f7fa; border: 1px solid #d8dee8; border-radius: 8px; padding: 14px; margin: 14px 0; }}
.paths {{ display: grid; grid-template-columns: repeat(auto-fit,minmax(420px,1fr)); gap: 20px; align-items: start; }}
.path {{ min-width: 0; }}
.node {{ border-left: 2px solid #ccd4df; margin: 8px 0 8px 8px; padding-left: 8px; }}
.node > summary {{ cursor: pointer; font-weight: 650; }}
.node[id] {{ scroll-margin-top: 16px; }}
.node:target {{ border-left-color: #d97706; background: #fff8e9; }}
.candidate {{ background: #fafbfc; border: 1px solid #e1e5eb; border-radius: 5px; margin: 6px 0; padding: 6px 9px; }}
.candidate > summary {{ cursor: pointer; }}
.candidate-list {{ margin-top: 8px; }}
.mini-board {{ display: grid; width: min(100%,360px); aspect-ratio: 1; margin: 8px 0; background-image: url('data:image/png;base64,{board_data}'); background-size: 100% 100%; }}
.mini-cell {{ position: relative; border: 1px solid #222; display: flex; align-items: center; justify-content: center; min-width: 0; }}
.mini-cell.unknown {{ background: #fff; }}
.region {{ position: absolute; top: 1px; left: 3px; font-size: 10px; }}
.queen-piece {{ width: 65%; height: 65%; background: url('data:image/png;base64,{queen_data}') center/contain no-repeat; }}
.ranks {{ position: absolute; bottom: 1px; left: 1px; right: 1px; display: flex; justify-content: center; gap: 2px; }}
.rank {{ border-radius: 3px; background: #e4e9f1; font-size: 9px; font-weight: 700; padding: 1px 3px; }}
.rank.information {{ background: #d7eaff; }} .rank.combined {{ background: #ffe3b3; }} .rank.safety {{ background: #d8f0d2; }}
.table-wrap {{ overflow-x: auto; }} table {{ border-collapse: collapse; width: 100%; }}
th,td {{ border-bottom: 1px solid #d8dee8; padding: 7px; text-align: left; vertical-align: top; }}
th {{ background: #f5f7fa; }} code {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
.warning {{ color: #9c2c2c; }} .terminal {{ padding: 8px; color: #344054; }}
a {{ color: #155eef; }}
</style></head>
<body>
<h1>Full heuristic search-path comparison</h1>
<div class="summary">
<div><strong>Puzzle:</strong> {puzzle_id}</div>
<div><strong>Traces:</strong> {html.escape(first_mode)} and {html.escape(second_mode)}</div>
<div><strong>Shared decision states with different rankings:</strong> {len(divergences)}</div>
<p>Each mode’s expandable tree shows every decision, candidate score, and branch result.
Boards display only known region cells; white cells are still unknown. Candidate badges
show that mode’s rank.</p>
</div>
<h2>All shared-state ranking divergences</h2>
{render_divergence_summary(divergences, first_mode, second_mode)}
<div class="paths">
<section class="path"><h2>{html.escape(first_mode.title())} full search tree</h2>{first_tree}</section>
<section class="path"><h2>{html.escape(second_mode.title())} full search tree</h2>{second_tree}</section>
</div>
<script>
document.addEventListener("click", event => {{
  const link = event.target.closest("a[href^='#']");
  if (!link) return;
  const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
  for (let item = target; item; item = item.parentElement) {{
    if (item.tagName === "DETAILS") item.open = true;
  }}
}});
</script>
</body></html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(document, encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Visualize two complete backtracking search traces and all shared-state ranking divergences."
    )
    parser.add_argument("first_trace", type=Path)
    parser.add_argument("second_trace", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(create_path_report(args.first_trace, args.second_trace, args.output))


if __name__ == "__main__":
    main()
