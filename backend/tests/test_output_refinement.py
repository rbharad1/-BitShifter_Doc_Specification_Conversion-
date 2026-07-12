from app.pipeline.output_refinement import OutputRefinementEngine


DETERMINISTIC_MARKDOWN = (
    "# Datasheet\n\n"
    "## Overview\n\nSummary text.\n\n"
    "## Registers\n\n- CONTROL\n- STATUS\n\n"
    "## Entities\n\n- RTC\n- Oscillator\n"
)


def test_rejects_refinement_that_drops_sections() -> None:
    refined = "I can polish it, but no markdown content was provided in your message."
    assert OutputRefinementEngine._is_safe_markdown_refinement(DETERMINISTIC_MARKDOWN, refined) is False


def test_rejects_refinement_missing_a_required_heading() -> None:
    refined = (
        "# Datasheet\n\n"
        "## Overview\n\nSummary text improved.\n\n"
        "## Registers\n\n- CONTROL\n- STATUS\n"
    )  # drops the Entities section
    assert OutputRefinementEngine._is_safe_markdown_refinement(DETERMINISTIC_MARKDOWN, refined) is False


def test_rejects_drastically_shorter_refinement() -> None:
    refined = "## Overview\n## Registers\n## Entities\n"
    assert OutputRefinementEngine._is_safe_markdown_refinement(DETERMINISTIC_MARKDOWN, refined) is False


def test_accepts_refinement_that_preserves_sections() -> None:
    refined = (
        "# Datasheet\n\n"
        "## Overview\n\nA clearer overview of the device and its purpose.\n\n"
        "## Registers\n\n- CONTROL register description\n- STATUS register description\n\n"
        "## Entities\n\n- RTC module\n- Oscillator module\n"
    )
    assert OutputRefinementEngine._is_safe_markdown_refinement(DETERMINISTIC_MARKDOWN, refined) is True
