from hardware_spec_compiler.extraction.clocks import ClockCandidate
from hardware_spec_compiler.extraction.deterministic import Frequency, ResetSignal
from hardware_spec_compiler.extraction.requirements import RequirementCandidate
from hardware_spec_compiler.extraction.signals import SignalCandidate
from hardware_spec_compiler.ir.models import NormativeStrength
from hardware_spec_compiler.validation.clocks_resets import validate_clocks_resets
from hardware_spec_compiler.validation.requirements import validate_requirements
from hardware_spec_compiler.validation.signals import validate_signals


def test_signal_validation_detects_conflicting_redeclarations() -> None:
    issues = validate_signals(
        [
            SignalCandidate(name="AWADDR", width=32, direction="input"),
            SignalCandidate(name="AWADDR", width=40, direction="output"),
        ]
    )

    assert {issue.code for issue in issues} == {
        "SIGNAL_WIDTH_CONFLICT",
        "SIGNAL_DIRECTION_CONFLICT",
    }


def test_clock_reset_validation_detects_frequency_and_polarity_conflicts() -> None:
    issues = validate_clocks_resets(
        [
            ClockCandidate(
                name="core_clk",
                frequency=Frequency(text="100 MHz", value=100, unit="MHz", hz=100_000_000),
            ),
            ClockCandidate(
                name="core_clk",
                frequency=Frequency(text="125 MHz", value=125, unit="MHz", hz=125_000_000),
            ),
        ],
        [
            ResetSignal(name="reset_n", polarity="active_low"),
            ResetSignal(name="reset_n", polarity=None),
        ],
    )

    assert {issue.code for issue in issues} == {
        "CLOCK_FREQUENCY_CONFLICT",
        "RESET_POLARITY_CONFLICT",
    }


def test_requirement_validation_detects_duplicate_ids() -> None:
    issues = validate_requirements(
        [
            RequirementCandidate(
                identifier="REQ-DMA-1",
                text="REQ-DMA-1 The DMA shall support burst transfers.",
                normative_strength=NormativeStrength.SHALL,
            ),
            RequirementCandidate(
                identifier="REQ-DMA-1",
                text="REQ-DMA-1 The DMA should expose status bits.",
                normative_strength=NormativeStrength.SHOULD,
            ),
        ]
    )

    assert [issue.code for issue in issues] == ["REQUIREMENT_ID_DUPLICATE"]
