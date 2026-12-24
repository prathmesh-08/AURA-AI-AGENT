
def text_analyzer(text: str) -> str:
    """
    Analyze text and return word count,
    character count and estimated reading time.
    """

    if not isinstance(text, str) or not text.strip():
        return "Error: Text cannot be empty."

    words = text.split()
    word_count = len(words)
    character_count = len(text)
    reading_time = max(1, (word_count + 199) // 200)

    return (
        f"Word count: {word_count}\n"
        f"Character count: {character_count}\n"
        f"Estimated reading time: {reading_time} minute(s)"
    )
