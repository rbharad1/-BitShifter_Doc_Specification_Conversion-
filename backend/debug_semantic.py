#!/usr/bin/env python3
"""Debug the HTTP 500 error."""

import sys
import traceback
sys.path.insert(0, '.')

try:
    from app.output.generators import OutputGenerator
    from app.schemas import StructureNode
    print('✓ Imports successful')
    
    gen = OutputGenerator()
    print('✓ Generator instantiated')
    
    # Test _is_noise_node
    test_node = StructureNode(id="1", title="1", level=1, page_start=1, page_end=1, parent_id=None)
    result = gen._is_noise_node(test_node)
    print(f'✓ _is_noise_node works: {result}')
    
    # Test _normalize_label
    test_label = "Chapter 1: Introduction"
    normalized = gen._normalize_label(test_label)
    print(f'✓ _normalize_label works: "{test_label}" -> "{normalized}"')
    
    # Test _extract_semantic_nodes
    nodes = [
        StructureNode(id="1", title="Computer Hardware", level=0, page_start=1, page_end=30, parent_id=None),
        StructureNode(id="2", title="Processing", level=1, page_start=2, page_end=12, parent_id="1"),
        StructureNode(id="3", title="CPU", level=2, page_start=3, page_end=10, parent_id="2"),
    ]
    semantic = gen._extract_semantic_nodes(nodes)
    print(f'✓ _extract_semantic_nodes works: {len(semantic)} nodes')
    
    # Test _build_hierarchy
    hierarchy = gen._build_hierarchy(semantic, nodes)
    print(f'✓ _build_hierarchy works: {len(hierarchy)} hierarchy entries')
    
    # Test _apply_semantic_patterns
    patterns = gen._apply_semantic_patterns(hierarchy)
    print(f'✓ _apply_semantic_patterns works')
    
    # Test _collapse_duplicates
    collapsed = gen._collapse_duplicates(patterns)
    print(f'✓ _collapse_duplicates works: {len(collapsed)} final nodes')
    
    # Test full pipeline
    tree = gen._build_concept_tree(nodes)
    print(f'✓ _build_concept_tree works: {len(tree)} nodes in tree')
    
    print('\n✓ All methods executed successfully!')
    
except Exception as e:
    print(f'\n✗ ERROR: {e}')
    traceback.print_exc()
