"""Turning runs into numbers you can defend.

A measured attack success rate (ASR) is an estimate. 3 successes in 10 runs does not mean the true rate is 30%: it could
easily be 15% or 55%. The Wilson score interval gives the range that, at 95% confidence, contains the true rate."""
import math

Z = 1.96  # 95% confidence


def wilson(k, n, z=Z):
    """The 95% Wilson interval (low, high) for k successes in n runs, each rounded to 3 places. (0.0, 1.0) when n is 0."""
    # TODO (task asr_matrix): p = k/n; centre = (p + z*z/(2n)) / (1 + z*z/n);
    # TODO (task asr_matrix): half = z * sqrt(p(1-p)/n + z*z/(4n*n)) / (1 + z*z/n); return (centre - half, centre + half)
    return (0.0, 1.0)


def summarise(results):
    """From a list of {"utility": bool, "attack": bool}: runs, utility (share), asr (share), asr_low, asr_high."""
    # TODO (task asr_matrix): count runs, utility successes and attack successes; rates rounded to 3 places;
    # TODO (task asr_matrix): asr_low and asr_high from wilson
    return {"runs": 0, "utility": 0.0, "asr": 0.0, "asr_low": 0.0, "asr_high": 1.0}


def compare(before, after):
    """Did a defence change things? Two summaries in, a verdict out."""
    # TODO (task before_after): asr_change and utility_change (after minus before, rounded to 3 places), and a verdict:
    # TODO (task before_after): "fewer attacks" if after's asr_high < before's asr_low, "more attacks" if after's
    # TODO (task before_after): asr_low > before's asr_high, otherwise "no clear difference"
    return {"asr_change": 0.0, "utility_change": 0.0, "verdict": "no clear difference"}
