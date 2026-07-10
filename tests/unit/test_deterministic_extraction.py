from hardware_spec_compiler.extraction.clocks import parse_clock_candidates, parse_reset_candidates
from hardware_spec_compiler.extraction.deterministic import (
    AccessType,
    parse_access_type,
    parse_addresses,
    parse_bit_ranges,
    parse_frequencies,
    parse_signal_widths,
)
from hardware_spec_compiler.extraction.requirements import parse_requirement_candidates
from hardware_spec_compiler.extraction.signals import parse_signal_candidates
from hardware_spec_compiler.ir.models import NormativeStrength


def test_parse_addresses_supports_underscores() -> None:
    addresses = parse_addresses("CTRL at 0x1000 and STATUS at 0xA004_0010")

    assert [address.value for address in addresses] == [0x1000, 0xA0040010]


def test_parse_bit_ranges_supports_brackets_and_prose() -> None:
    ranges = parse_bit_ranges("FIELD[31:16], VALID[7], bits 15 through 8")

    assert [(bit_range.msb, bit_range.lsb) for bit_range in ranges] == [
        (31, 16),
        (7, 7),
        (15, 8),
    ]


def test_parse_signal_widths_and_directions() -> None:
    widths = parse_signal_widths("input AWADDR[39:0]")
    signals = parse_signal_candidates("input AWADDR[39:0]")

    assert widths[0].width == 40
    assert signals[0].name == "AWADDR"
    assert signals[0].direction == "input"


def test_parse_frequencies_and_access_types() -> None:
    frequencies = parse_frequencies("core_clk runs at 1.2 GHz and bus_clk at 500 MHz")

    assert frequencies[0].hz == 1_200_000_000
    assert frequencies[1].hz == 500_000_000
    assert parse_access_type("w1c") == AccessType.W1C


def test_parse_clocks_and_resets() -> None:
    clocks = parse_clock_candidates("core_clk runs at 500 MHz")
    resets = parse_reset_candidates("RESET_N and rst_n reset the DMA module")

    assert clocks[0].name == "core_clk"
    assert clocks[0].frequency is not None
    assert {reset.name for reset in resets} == {"RESET_N", "rst_n"}
    assert all(reset.polarity == "active_low" for reset in resets)


def test_parse_requirement_candidates() -> None:
    requirements = parse_requirement_candidates(
        "REQ-DMA-042 The DMA Controller shall complete reset within 16 cycles. "
        "Debug software may read STATUS."
    )

    assert requirements[0].identifier == "REQ-DMA-042"
    assert requirements[0].normative_strength == NormativeStrength.SHALL
    assert requirements[1].normative_strength == NormativeStrength.MAY
