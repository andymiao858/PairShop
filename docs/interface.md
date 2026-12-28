# Input and replay contract

## Instances and schedules

Use a conventional .fjs file (jobs, machines, optional average on the first line, then one line per job with operation count, option count per operation and 1-based machine / positive integer time pairs). The parser assigns 0-based operation IDs in file order and subtracts one from machine labels. Job and operation position can be recovered from those ordered counts. UTF-8 JSON is also accepted:

    {"operations":[{"operation":7,"machine":2,"duration":1.5}],"precedences":[]}

Each eligible machine has one row. An edge is {"before":7,"after":8}. Preserve nonnegative integer identifiers exactly across both plans. The CSV header must include operation,machine,start,end. JSON accepts a list of the same records, or dense [machine,start,end] triples in operation order. Imported times must be finite, durations positive, with absolute duration tolerance 1e-9. Precedence and capacity checks compare actual times without rounding. Caller must supply a single time unit and convert external calendars beforehand. Static nonpreemptive operations, machines with capacity one, all jobs available at zero, no setup, transport, downtime or release calendars. Extra JSON keys have no semantics. Never drop additional constraints silently when converting other models.

## Public functions

- instance(path) and read_plan(path) parse files. validate(instance, rows, reported=None) returns a Plan with queue and technological predecessors. The optional reported field is the claimed maximum completion time. AuditError.code gives the diagnostic category. Missing schema fields can also raise KeyError. Invalid schedules must not enter replay.
- durations(plans, n=4096, seed=0, cv=.2, rho=.5, stream='evaluation', batch=512) yields batches keyed by (operation,machine). A shared machine Gaussian factor and an independent operation–machine Gaussian factor have weights sqrt(rho) and sqrt(1-rho). The duration multiplier is exp(sigma Z - sigma²/2) with sigma² = log(1 + cv²). rho describes the log scale. An operation moved to another machine reads another option-specific draw. This is a coupling assumption. Replacing it could change both discordant cells even at identical marginal probabilities.
- PCG64 seeds use SHA-256 of compact JSON arrays [seed,float(rho),stream,"machine",m] or [seed,float(rho),stream,"op",i,m]. Preserve the exact seed type and NumPy version. Pass the same iterator to compare. Use a distinct stream for calibration. For supplied draws use columns operation,machine,s0,s1,... with one strictly positive duration per option and scenario. Columns represent shared worlds. Keep their order. PairShop cannot infer whether separately collected files represent the same worlds.
- replay(plan, table, rule='early', trace=False) returns makespans (or a dictionary of operation completion arrays when trace=True). 'floor' additionally imposes each planned start as a lower bound. Obtain actual start by subtracting the corresponding draw. Both rules keep each original order. A queue-only input cannot identify floor times and is not accepted by the timed-plan importer.
- compare(a,b,draws) returns early_A, early_B, floor_A, floor_B. counts(a,b,deadline) uses completion <= deadline. Rescued means A late and B on time. New misses means A on time and B late. delta_pp = 100*(rescued-new_misses)/n. Comparing signs gives a sample reversal only if their product is negative. A tie is reported separately.
- Replay traverses each graph once per batch. For n scenarios, V operations and E arcs, work is O(n(V+E)). Peak working memory scales with batch times the number of operations and used alternatives plus retained result vectors. Machine sorting and input validation are separate. The default batch can be reduced in the API.

## Rare cases

Zero variability preserves the original times under floor and may compress idle time under early. A deadline exactly equal to completion counts as met. Identical solutions and negative effects are retained. The software evaluates assumed durations. It cannot certify field reliability or infer an optimal plan. Do not report scenario or seed counts as numbers of independent shop instances.

## Generation and screening

portfolio(data, size=12, seed=17) returns validated candidates. Only operations whose parents are already placed are eligible. Append to a machine at the later of its availability and the operation release. Candidate 0 minimizes (finish, start). The next two minimize (start, minus tail, finish) and (minus tail, finish). Tail is the sum of minimum processing times on the longest remaining technological path, including the operation. Further candidates minimize start + U[.75,1.25] duration - .18 U[.65,1.35] tail. The latter factor is fixed per operation per candidate. Ties use finish where applicable, then operation and machine identifiers. No duplicate filtering. Each additional construction has an independent deterministic Python Random stream keyed by seed and position. Worst-case enumeration visits at most V times the total number of modes per candidate, plus sorting and precedence work.

solve(data, deadline, size=12, screen=256, n=2048, rule="early", seed=17, cv=.2, rho=.5, incumbent=None) returns selected plan, nominal comparator and report. Pass schedule rows as incumbent. The CLI --n default is 4096. samples() passes [plan.identity, seed] to durations, with streams screen or holdout. choose minimizes missed deadlines then sample mean, nominal makespan and index. The holdout replays both rules on the same two fixed plans. Compare CLI has a separate seed contract. Do not expect identical draws across solve and compare. Use a new folder for each solve. Solve is for modelled durations only. For empirical tables use compare --draws. Durations are positive in instance units. Each CSV uses machine, then time order. Predicted service levels are model estimates, not delivery commitments.

## Reports and solver adapters

report(data, deadline, out, a=None, b=None, engine="pairshop", seed=17, cv=.2, rho=.5, n=2048, screen=256, size=12, rule="early", seconds=5) returns a dictionary of metrics and writes an offline HTML view plus all data. Pass both timed row lists or neither. The CLI default for --n is 4096. To reproduce the paper always set --n 2048. Numeric keys follow samples() and the holdout stream of solve. Filtering does not resimulate. For externally supplied plans only the saved operations and times are modelled. No arbitrary third-party constraints are transferred. Reading a JSON file with an instance key and no top-level operations unwraps instance and ignores stored schedules.

For PyJobShop call from_pyjobshop(data, result, task_ids, machine_ids), with arrays mapping task and resource indices to PairShop IDs. Use a complete schedule with one mandatory task per operation and one machine per chosen mode. For JobShopLib call from_jobshoplib(data, schedule, task_ids, machine_ids), mapping operation_id and machine_id to original IDs. Both return validated Plan objects. Only the static subset is represented. Do not export optional tasks, setup times, multiple resources, release dates or breaks. Integer positive durations are required by the live model builders. pyjobshop_plan(data, seconds=5, seed=17) and jobshoplib_plan(data, policy="mwr") return (plan,status). The available policy breaks machine availability ties by the lower remapped ID. Output indices are restored before validation. See tests/test_reports.py for non-consecutive IDs.


## Paired summaries

    import pairshop as ps
    import json
    from pathlib import Path
    r = json.loads(Path("dispatch_example/report.json").read_text())
    print(ps.paired_summary(r["results"]["early"]))

Both plans must have been evaluated on the same draws. For N independently sampled batches, let W count successes only for B, and L only for A. net_pp is 100(W−L)/N. changed_pct is 100(W+L)/N and cancelled_pct is 200 min(W,L)/N. The latter two use all batches as denominator. se_pp is the sample standard error of the paired difference in percentage points, conditional on the fixed pair and deadline. With one draw it is undefined (None). The counts do not quantify uncertainty across shops, production models or deadlines.


## Many schedules

Supply a sequence of validated Plan objects from validate or portfolio for one instance to evaluate_pool. Keys early and floor each contain a K by N floating point array, K schedules by N aligned draws. The order of the rows follows the input. No automatic duplicate removal is performed. Changing only the deadline needs no new simulation. pair_counts(matrix, deadline) yields one dictionary per i < j, in input order. A means row i, B means row j. Do not combine rows evaluated on different streams. The pool stream is separate from the report and selection streams. Identical seeds across those interfaces do not imply identical draws.

coupling="option" shares the residual shock for the same operation on the same machine. With coupling="operation" the residual follows the operation when reassigned. Both models share each machine shock across plans, use log-scale correlation rho within a machine and have the same within-plan distribution for a fixed route. They imply different joint outcomes across plans. Input uncertainty remains a modelling assumption. Do not interpret independent marginal samples as matched shifts.

For K plans, N scenarios and a fixed number of policies, returned arrays take O(KN) space plus per-batch replay workspace. Generating all pair summaries still scans K(K−1)/2 pairs of N outcomes. Consume the iterator incrementally if needed. A pool is an evaluation tool. If you optimize on that pool's draws, use fresh draws before reporting the chosen plan's service level.
