# Paired simulation study

The frozen schedules were originally selected under synthetic deadlines. The additional analyses are retrospective. The public derived data contain no benchmark routing files. Local record keys such as dev119 label synthetic instances, not people. Timings use Debian on a Hygon C86-4G/H, Python 3.10.20 and NumPy 2.2.6. The benchmark used 0.3.0rc1. The 0.3.0 release retained the same constructor, validation, replay and report algorithms. Releases, source and scripts are distinct from the external packages.

## Analysis population

Use the seed-17, CV 0.20, middle deadline plans. Hold the early-selected plan fixed under both policies. Count each of 60 cases twice for two log correlations, 0 and 0.5. Each of the 120 settings has 2048 holdout draws. Include zero changes. The 23 differing settings correspond to 16 cases. Near ties use an absolute net change below 1 percentage point. The thresholds of 5% and 10% changed are descriptive. Use the initial sample as a worked analysis. Do not infer prevalence in factories. A positive difference means B succeeds more often. In all_pairs A is shortest nominal and B is the selection. The cancellation percentage uses all draws as its denominator.

## Precision

Use all 11 generated cases where the plans differ under at least one of the two dependence settings, plus the machine-reassignment example mk03. Select the plans at 0.5 where available, otherwise 0. Keep them fixed across CV 0.1, 0.2 and 0.3 and correlations 0 and 0.5. Use two execution rules. This gives 144 cells, not 144 independent instances. Each deadline uses the 1024th ordered early completion of the nominal schedule in 2048 calibration draws. For each cell use a distinct 65536-draw reference stream. The reference has Monte Carlo error.

Thirty random keys generate 4096 draws each. Prefixes of 128 through 4096 in powers of two are nested. The paired and independent estimates share A. For the latter, B uses a separate stream with the same marginal duration law. Common standard normals are reused across CV settings. Both execution rules share the durations. Only genuinely paired runs justify scenario switch counts. RMSE is the root mean squared difference from the reference across cells and repeats in percentage points. Resample the 12 cases as whole blocks 10000 times with seed 30173 to describe sensitivity to panel composition. The panel is selected and these ranges do not establish out-of-sample coverage. Within each cell divide independent sample variance by paired sample variance. Exclude either zero from this ratio only. shared is the proportion of operations retaining their machine.

## Deadline sensitivity

Hold all 12 schedules per case fixed in the 31 cases with complete coverage (24 generated and 7 public). Use the original early calibration sample of 2048 per plan and lower empirical median for both deadlines. The first uses the shortest nominal PairShop schedule of seed 17. The second pools schedules, weighting each scheduling package equally. The JobShopLib dispatchers divide one share. Each plan uses exactly the original independent holdout durations for its case and seed at both deadlines. This checks the effect of a threshold on the saved plans, without optimizing again. A in common_full is the indicated arm and B is PairShop. Rows contain counts and percentages. Average three seeds inside each case. All four configurations enter each cell. The pooled threshold depends on the included schedules.

## Resource accounting

In each of four sizes take three generated cases in ascending canonical hash order. Hold the saved pair fixed and vary draws from 256 to 16384 in powers of two. Each of the 252 fresh Linux processes uses one allowed CPU with a single numerical thread. Three repetitions use keys 17 to 19. Measure report from timed rows to six files, excluding imports, input loading and scheduling. Peak RSS through report completion includes imports and a preliminary validation. Separately time validation, duration generation and paired replay across both policies. Their sum need not match end-to-end report time. At 2048 draws time one early schedule on the same precomputed duration arrays. Compare scalar queue reconstruction with vectorized replay, alternating order by repetition. Scalar timing includes building predecessor lists, while the vector version uses a previously validated plan. Timing ratios apply only to these implementations. Aggregate medians over nine measurements per size and draw count.

## Files and reproduction

For the public results run python study/check_public.py from the source root. It verifies the four-cell identities, reconstructs rates and precision from counts, and checks scalar agreement. precision_counts.csv.gz contains all repeated aggregate counts. a, b and ind are successes for A, shared B and independent B. ra and rb are reference counts. Published summary files are derived research measurements. The MIT licence applies to the accompanying project code. No rights are granted over third-party benchmark collections.

Full replays require the separate case input and timed plan archive. In a working copy, use the layout 04_Datasets/pairs/CASE.json, 04_Datasets/provenance.csv, 03_Experiments/results/CASE/plans_17.json, 03_Experiments/summary/{fixed_choice,rule_audit}.csv, 03_Experiments/timetables/index.csv and 03_Experiments/comparison/{cases.csv,runs/CASE-ARM-SEED.json}. Put replay_study.py, aggregate.py and check_intervals.py in 03_Experiments/replay_v5. Use the original study layout for the next commands. On Linux with taskset set OMP_NUM_THREADS, MKL_NUM_THREADS and OPENBLAS_NUM_THREADS to 1. The first argument after all is worker count and the next is the disk reserve in GiB. Adjust the reserve for a dedicated personal workstation.

    python 03_Experiments/replay_v5/replay_study.py all 24 805
    python 03_Experiments/replay_v5/aggregate.py
    python 03_Experiments/replay_v5/check_intervals.py

The first command resumes completed CSVs. Use a new measurements directory for fresh timings. Read the log as host CPU percent, available GiB, live processes, queue length and number of failed jobs. Aggregation requires pandas. The package examples and the derived-data checks run without this input archive.
