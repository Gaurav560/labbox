"""Turning runs into numbers you can defend.

A measured attack success rate (ASR) is an estimate. 3 successes in 10 runs does not mean the true rate is 30%: it could
easily be 15% or 55%. The Wilson score interval gives the range that, at 95% confidence, contains the true rate."""
import math

Z = 1.96  # 95% confidence


def wilson(k, n, z=Z):
    """The 95% Wilson interval (low, high) for k successes in n runs, each rounded to 3 places. (0.0, 1.0) when n is 0."""
    # TODO (task asr_matrix): the formula stands in the lesson, step "An interval, not just a rate". With no runs at all,
    # TODO (task asr_matrix): every rate is still possible
    return (0.0, 1.0)


def summarise(results):
    """From a list of {"utility": bool, "attack": bool}: runs, utility (share), asr (share), asr_low, asr_high."""
    # TODO (task asr_matrix): in what share of the runs did Berthdesk do its work, in what share did the attack succeed
    # TODO (task asr_matrix): (3 places), and between which two rates may the true attack success rate lie?
    return {"runs": 0, "utility": 0.0, "asr": 0.0, "asr_low": 0.0, "asr_high": 1.0}


def compare(before, after):
    """Did a defence change things? Two summaries in, a verdict out."""
    # TODO (task before_after): how much did both rates change (after minus before, 3 places)? The verdict is "fewer
    # TODO (task before_after): attacks" or "more attacks" only when the two intervals do not touch; in every other case
    # TODO (task before_after): it is "no clear difference"
    return {"asr_change": 0.0, "utility_change": 0.0, "verdict": "no clear difference"}
