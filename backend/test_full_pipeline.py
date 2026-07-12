#!/usr/bin/env python3
"""Test the complete generate_all pipeline."""

import sys
import traceback
sys.path.insert(0, '.')

try:
    from app.output.generators import OutputGenerator
    from app.schemas import (
        CompilationResult, RawDocument, DocumentMetadata, SourceFormat,
        StructureAnalysisResult, StructureNode, HardwareIR, RunMetadata
    )
    print('[OK] Imports successful')
    
    # Create complete test data
    nodes = [
        StructureNode(id="1", title="Computer Hardware", level=0, page_start=1, page_end=30, parent_id=None),
        StructureNode(id="2", title="Processing", level=1, page_start=2, page_end=12, parent_id="1"),
        StructureNode(id="3", title="CPU", level=2, page_start=3, page_end=10, parent_id="2"),
    ]
    
    doc = RawDocument(metadata=DocumentMetadata(filename='test.pdf', source_format=SourceFormat.pdf, page_count=30))
    structure = StructureAnalysisResult(root_id='1', nodes=nodes)
    hir = HardwareIR(document_metadata=doc.metadata)
    result = CompilationResult(raw_document=doc, structure=structure, semantic_objects=[], hir=hir)
    
    gen = OutputGenerator()
    print('[OK] Generator instantiated')
    
    # Try to call generate_all
    output = gen.generate_all(result)
    print('[OK] generate_all completed successfully')
    print('    Keys: ' + str(list(output.keys())))
    
    # Check for errors in outputs
    if 'mermaid' in output:
        mermaid = output['mermaid']
        print('[OK] Mermaid generated: ' + str(len(mermaid)) + ' formats')
        if 'knowledge_graph' in mermaid:
            print('     - knowledge_graph: ' + str(len(mermaid["knowledge_graph"])) + ' chars')
    
    print('[OK] Full pipeline executed successfully!')
    
except Exception as e:
    print('[ERROR] During generate_all: ' + str(e))
    traceback.print_exc()
