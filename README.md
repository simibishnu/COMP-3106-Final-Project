# COMP-3106-Final-Project
Partially Observable LinkedIn Queens Solver 

## To run visualization
Command to run from repository root:
python visualize_solver.py {puzzle_num} --delay {delay} --heuristic {heuristic}

If no arguments are given then by default the puzzle id is 170, delay is 0.25, and heuristic is combined

--delay 0 gives the fastest playback of the puzzle solving algorithm

## Trace heuristic decisions

Generate traces for the safety, information, and combined heuristic modes on
the same puzzle:

```text
python trace_heuristics.py 170
```

By default, three JSONL traces are written to `results/traces/`, one per mode. To
choose another output directory:

```text
python trace_heuristics.py 170 --output-dir path/to/traces
```

Find the first shared board/observation state where two modes rank candidates
differently:
```text
python compare_traces.py {path to one mode's trace} {path to another mode's trace}
```

For example:
```text
python compare_traces.py results/traces/puzzle_170_information.jsonl results/traces/puzzle_170_combined.jsonl
```

Use `--divergence N` to inspect the Nth shared decision state with a different
candidate order. For example, `--divergence 3` selects the third such state.
The default is `1`.

Create an HTML view of that first difference, including the observed board,
ranked candidate cells, score components, and candidate outcomes:

```text
python visualize_trace_diff.py results/traces/puzzle_170_information.jsonl results/traces/puzzle_170_combined.jsonl results/traces/puzzle_170_information_vs_combined.html
```

Choose another state with `--divergence N`:

```text
python visualize_trace_diff.py results/traces/puzzle_170_information.jsonl results/traces/puzzle_170_combined.jsonl results/traces/puzzle_170_divergence_3.html --divergence 3
```

To compare the complete search trees and list every shared state where the
candidate orders differ, create a full-path report:

```text
python visualize_trace_paths.py results/traces/puzzle_170_information.jsonl results/traces/puzzle_170_combined.jsonl results/traces/puzzle_170_full_paths.html
```

The report has an expandable tree for each mode and a divergence table linking
to the corresponding decisions. Expand a candidate to follow its recursive
branch.

Each trace contains ranked candidate decisions, the known board and region
observations at that decision, and the outcome of each candidate attempt.
`node_id` links a candidate result to the decision that tried it;
`child_node_id` links recursive search results. The solver trace records only
the agent's known observations, not hidden region labels. Board grids,
candidate lists, and stats remain structured JSON values in each event.
