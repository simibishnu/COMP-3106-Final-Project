import argparse
import json
from collections import defaultdict
from pathlib import Path


def read_decisions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as trace_file:
        return [
            event
            for line in trace_file
            if (event := json.loads(line))["event"] == "decision"
        ]


def state_key(decision: dict) -> str:
    return json.dumps(
        [
            decision["queen_grid"],
            decision["observed_regions"],
            decision["selected_row"],
        ],
        separators=(",", ":"),
    )


def candidate_order(decision: dict) -> list[tuple[int, int]]:
    return [tuple(candidate["cell"]) for candidate in decision["candidates"]]


def find_divergences(first_path: Path, second_path: Path) -> list[dict]:
    first_decisions = read_decisions(first_path)
    second_by_state = defaultdict(list)
    for decision in read_decisions(second_path):
        second_by_state[state_key(decision)].append(decision)

    divergences = []
    occurrence_by_state = defaultdict(int)
    for first in first_decisions:
        key = state_key(first)
        occurrence = occurrence_by_state[key]
        occurrence_by_state[key] += 1
        matching = second_by_state.get(key, [])
        if occurrence >= len(matching):
            continue

        second = matching[occurrence]
        first_order = candidate_order(first)
        second_order = candidate_order(second)
        if first_order != second_order:
            divergences.append({
                "divergence_number": len(divergences) + 1,
                "state": {
                    "depth": first["depth"],
                    "selected_row": first["selected_row"],
                    "queen_grid": first["queen_grid"],
                    "observed_regions": first["observed_regions"],
                },
                "first_trace": {
                    "file": str(first_path),
                    "node_id": first["node_id"],
                    "candidate_order": first_order,
                },
                "second_trace": {
                    "file": str(second_path),
                    "node_id": second["node_id"],
                    "candidate_order": second_order,
                },
            })

    return divergences


def find_first_divergence(first_path: Path, second_path: Path) -> dict | None:
    divergences = find_divergences(first_path, second_path)
    return divergences[0] if divergences else None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Find the first shared observed state with different candidate rankings."
    )
    parser.add_argument("first_trace", type=Path)
    parser.add_argument("second_trace", type=Path)
    parser.add_argument(
        "--divergence",
        type=int,
        default=1,
        help="1-based number of the shared state with different candidate order (default: 1)",
    )
    args = parser.parse_args()

    divergences = find_divergences(args.first_trace, args.second_trace)
    if not divergences:
        print("No shared decision state with different candidate order was found.")
        return

    if not 1 <= args.divergence <= len(divergences):
        parser.error(
            f"--divergence must be between 1 and {len(divergences)} "
            f"for these traces"
        )

    print(json.dumps(divergences[args.divergence - 1], indent=2))


if __name__ == "__main__":
    main()
