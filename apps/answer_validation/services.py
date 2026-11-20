def is_correct(answer_text, expected_answer):
    """Approved comparison: exact string equality after outer whitespace trim."""
    return answer_text.strip() == expected_answer.strip()
