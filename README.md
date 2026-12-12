# COMP-3106-Final-Project
Partially Observable LinkedIn Queens Solver 

## To run visualization
Run a visualization of the solver agent solving a puzzle.

```text
python visualize_solver.py {puzzle_num} --delay {delay} --heuristic {heuristic}
```

If no arguments are given then by default the puzzle id is 170, delay is 0.25, and heuristic is combined.

## Trace heuristic decisions

Generate traces for the safety, information, and combined heuristic modes on the same puzzle:

```text
python trace_heuristics.py 170
```

By default, three JSONL traces are written to `results/traces/`, one per mode. To choose another output directory:

```text
python trace_heuristics.py 170 --output-dir path/to/traces
```

Create an HTML view of that first difference, including the observed board,
ranked candidate cells, score components, and candidate outcomes. Must include the paths to the traces and the output path. 

For example, to create a trace that compares info-only's search tree and combined's search-tree on puzzle 170, run:

```text
python visualize_trace_paths.py results/traces/170/puzzle_170_information.jsonl results/traces/170/puzzle_170_combined.jsonl results/traces/170/puzzle_170_full_paths_info_vs_combined.html
```

The report has an expandable tree for each mode and a divergence table linking to the corresponding decisions. Expand a candidate to follow its recursive branch.

Each trace contains ranked candidate decisions, the known board and region observations at that decision, and the outcome of each candidate attempt.

`node_id` links a candidate result to the decision that tried it;
`child_node_id` links recursive search results. The solver trace records only the agent's known observations, not hidden region labels. Board grids, candidate lists, and stats remain structured JSON values in each event.
