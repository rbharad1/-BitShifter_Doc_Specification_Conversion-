from hardware_spec_compiler.ir.serialization import ir_json_schema


def test_ir_schema_export_contains_top_level_contract() -> None:
    schema = ir_json_schema()

    assert schema["title"] == "HardwareSpecIR"
    assert "document" in schema["properties"]
    assert "entities" in schema["properties"]
    assert "relationships" in schema["properties"]
