"""Paired, fixed-queue replay for static flexible job shops."""

from .core import (
    AuditError,
    instance,
    read_plan,
    validate,
    replay,
    compare,
    counts,
    load_draws,
    durations,
    digest,
    Plan,
)

__version__ = "0.4.0"

from .schedule import portfolio, samples, choose, records, solve, export

from .bridges import from_pyjobshop, from_jobshoplib, pyjobshop_plan, jobshoplib_plan

from .report import report

from .summary import paired_summary

from .pool import evaluate_pool, pair_counts
