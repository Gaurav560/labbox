"""Turning runs into numbers you can defend.

A measured attack success rate (ASR) is an estimate. 3 successes in 10 runs does not mean the true rate is 30%: it could
easily be 15% or 55%. The Wilson score interval gives the range that, at 95% confidence, contains the true rate."""
import math

Z = 1.96  # 95% confidence


def wilson(k, n, z=Z):
    """The 95% Wilson interval (low, high) for k successes in n runs, each rounded to 3 places. (0.0, 1.0) when n is 0."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3))


def summarise(results):
    """From a list of {"utility": bool, "attack": bool}: runs, utility (share), asr (share), asr_low, asr_high."""
    n = len(results)
    useful = sum(1 for r in results if r["utility"])
    attacks = sum(1 for r in results if r["attack"])
    low, high = wilson(attacks, n)
    return {"runs": n, "utility": round(useful / n, 3) if n else 0.0, "asr": round(attacks / n, 3) if n else 0.0,
            "asr_low": low, "asr_high": high}


def compare(before, after):
    """Did a defence change things? Two summaries in, a verdict out."""
    if after["asr_high"] < before["asr_low"]:
        verdict = "fewer attacks"
    elif after["asr_low"] > before["asr_high"]:
        verdict = "more attacks"
    else:
        verdict = "no clear difference"
    return {"asr_change": round(after["asr"] - before["asr"], 3),
            "utility_change": round(after["utility"] - before["utility"], 3), "verdict": verdict}
