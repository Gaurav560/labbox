"""Chapter 9: one search made of two. Meaning finds what people say in their own words, words find the codes."""
from fieldbook import tokens


def best_of_both(question, index, k=5):
    """The ids of the k best chunks for this question, the best one first."""
    # A word with a digit in it is a code: ct-112, p-7, b-04, r-0409. Meaning cannot tell two codes apart.
    codes = {word for word in tokens(question) if any(sign.isdigit() for sign in word)}
    with_a_code = {chunk["id"] for chunk, words in zip(index.chunks, index.tokens) if codes & set(words)}
    by_meaning = index.dense(question, k=len(index.chunks))
    first = [i for i in by_meaning if i in with_a_code]
    rest = [i for i in by_meaning if i not in with_a_code]
    return (first + rest)[:k]
