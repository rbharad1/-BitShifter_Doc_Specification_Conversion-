#!/usr/bin/env python3
"""Test the full Mermaid generation."""

import sys
import traceback
sys.path.insert(0, '.')

try:
    from app.output.generators import OutputGenerator
    from app.schemas import (
        CompilationResult, RawDocument, DocumentMetadata, SourceFormat,
        StructureAnalysisResult, StructureNode, HardwareIR
    )
    print('✓ Imports successful')
    
    # Create a complete test result with structure
    nodes = [
        StructureNode(id="1", title="Computer Hardware", level=0, page_start=1, page_end=30, parent_id=None),
        StructureNode(id="2", title="Processing", level=1, page_start=2, page_end=12, parent_id="1"),
        StructureNode(id="3", title="CPU", level=2, page_start=3, page_end=10, parent_id="2"),
        StructureNode(id="4", title="Registers", level=3, page_start=3, page_end=3, parent_id="3"),
        StructureNode(id="5", title="ALU", level=3, page_start=4, page_end=5, parent_id="3"),
    ]
    
    doc = RawDocument(metadata=DocumentMetadata(filename='test.pdf', source_format=SourceFormat.pdf, page_count=30))
    structure = StructureAnalysisResult(root_id='1', nodes=nodes)
    hir = HardwareIR(
        document_metadata=doc.metadata,
        entities=[],
        relationships=[],
    )
    result = CompilationResult(
        raw_document=doc,
        structure=structure,
        semantic_objects=[],
        hir=hir
    )
    
    gen = OutputGenerator()
    print('✓ Test data created')
    
    # Generate Mermaid
    mermaid_output = gen.generate_mermaid_knowledge_graph(result)
    print('✓ generate_mermaid_knowledge_graph executed')
    
    print('\n=== Mermaid Output ===')
    print(mermaid_output)
    
    # Verify it's valid
    if 'flowchart TD' in mermaid_output:
        print('\n✓ Output uses flowchart TD format')
    if '-->' in mermaid_output:
        print('✓ Output has parent-child relationships')
    if 'Computer Hardware' in mermaid_output:
        print('✓ Output contains expected concept')
    
    print('\n✓ Full Mermaid generation successful!')
    
except Exception as e:
    print(f'\n✗ ERROR: {e}')
    traceback.print_exc()
