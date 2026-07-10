from hardware_spec_compiler.extraction.deterministic import AccessType, BitRange, ParsedAddress
from hardware_spec_compiler.extraction.registers import RegisterCandidate, RegisterFieldCandidate
from hardware_spec_compiler.ingestion.models import SourceLocation
from hardware_spec_compiler.validation.registers import validate_registers


def test_register_validation_detects_field_overlap_and_width_exceedance() -> None:
    location = SourceLocation(document_id="doc-1")
    register = RegisterCandidate(
        name="CTRL",
        offset=ParsedAddress(text="0x1000", value=0x1000),
        width=8,
        source_location=location,
        fields=[
            RegisterFieldCandidate(
                name="ENABLE",
                bit_range=BitRange(text="[3:0]", msb=3, lsb=0),
                access=AccessType.RW,
                source_location=location,
            ),
            RegisterFieldCandidate(
                name="MODE",
                bit_range=BitRange(text="[4:2]", msb=4, lsb=2),
                access=AccessType.RO,
                source_location=location,
            ),
            RegisterFieldCandidate(
                name="TOO_WIDE",
                bit_range=BitRange(text="[8]", msb=8, lsb=8),
                access=AccessType.RO,
                source_location=location,
            ),
        ],
    )

    issues = validate_registers([register])

    assert {issue.code for issue in issues} == {
        "REGISTER_FIELD_OVERLAP",
        "REGISTER_FIELD_RANGE_EXCEEDS_WIDTH",
    }


def test_register_validation_detects_duplicate_offsets() -> None:
    location = SourceLocation(document_id="doc-1")

    issues = validate_registers(
        [
            RegisterCandidate(
                name="CTRL",
                offset=ParsedAddress(text="0x1000", value=0x1000),
                width=32,
                source_location=location,
            ),
            RegisterCandidate(
                name="STATUS",
                offset=ParsedAddress(text="0x1000", value=0x1000),
                width=32,
                source_location=location,
            ),
        ]
    )

    assert [issue.code for issue in issues] == ["REGISTER_OFFSET_DUPLICATE"]
