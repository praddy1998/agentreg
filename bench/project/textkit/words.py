def word_count(text):
    """Count words, case-insensitive."""
    counts = {}
    for word in text.lower().split():
        counts[word] = counts.get(word, 0) + 1
    return counts
