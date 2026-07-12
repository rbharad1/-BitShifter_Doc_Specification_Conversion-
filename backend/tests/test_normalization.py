from app.pipeline.service import PipelineService


def test_rule_normalization_for_register_signal_and_timing() -> None:
    sample = b"""
NORMALIZATION SAMPLE

1 Register Table
Register | Address | Reset | Access | Description
CTRL | 0x0a | 0x00 | r/w | control

2 Signal Table
Signal | Direction | Type | Reset | Description
irq | out | logic | 0x0f | irq line

3 Timing Table
Signal | Min | Typ | Max | Units | Description
t_clk | 1 | 2 | 3 | ns | clock period
""".strip()

    result = PipelineService().compile("normalize.txt", sample)

    reg = result.hir.register_entries[0]
    assert reg.address == "0x0A"
    assert reg.reset == "0x00"
    assert reg.access == "RW"

    sig = result.hir.signal_entries[0]
    assert sig.direction == "output"
    assert sig.reset == "0x0F"

    timing = result.hir.timing_constraints[0]
    assert timing.units == "ns"
    assert timing.minimum == "1.0"
    assert timing.maximum == "3.0"
