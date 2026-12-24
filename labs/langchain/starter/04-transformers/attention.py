"""Two small pieces of a transformer, in plain Python: softmax with a temperature, and attention weights."""
import math


def softmax(scores: list[float], temperature: float = 1.0) -> list[float]:
    # TODO (task softmax_temperature): return the scores as probabilities, sharper for a low temperature, flatter for a
    #   high one. It must also work for large scores such as 1000.
    return scores


def attention(query: list[float], keys: list[list[float]]) -> list[float]:
    # TODO (task attention_weights): return how much the query looks at each key, as weights that add up to 1.
    return [0.0 for _ in keys]
