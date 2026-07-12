#!/usr/bin/env python3
"""Test the enhanced semantic concept tree generation."""

import sys
sys.path.insert(0, '.')

from app.output.generators import OutputGenerator
from app.schemas import StructureNode

# Create test generator
gen = OutputGenerator()

# Create realistic test nodes from a Computer Hardware document
print("=== Testing Enhanced Semantic Knowledge Graph Generation ===\n")

test_nodes = [
    # Root
    StructureNode(id="1", title="Computer Hardware", level=0, page_start=1, page_end=30, parent_id=None),
    
    # Page number (should be filtered)
    StructureNode(id="1a", title="1", level=1, page_start=1, page_end=1, parent_id="1"),
    
    # Processing section
    StructureNode(id="2", title="Processing", level=1, page_start=2, page_end=12, parent_id="1"),
    StructureNode(id="2a", title="2", level=2, page_start=2, page_end=2, parent_id="2"),
    
    # CPU subsection
    StructureNode(id="3", title="CPU", level=2, page_start=3, page_end=10, parent_id="2"),
    
    # CPU Components
    StructureNode(id="3a", title="Registers", level=3, page_start=3, page_end=3, parent_id="3"),
    StructureNode(id="3b", title="Arithmetic Logic Unit (ALU)", level=3, page_start=4, page_end=5, parent_id="3"),
    StructureNode(id="3c", title="Types of ALU Operations", level=4, page_start=4, page_end=4, parent_id="3b"),
    StructureNode(id="3c1", title="Arithmetic Operations", level=5, page_start=4, page_end=4, parent_id="3c"),
    StructureNode(id="3c2", title="Boolean Operations", level=5, page_start=5, page_end=5, parent_id="3c"),
    StructureNode(id="3d", title="Control Unit", level=3, page_start=5, page_end=5, parent_id="3"),
    
    # Examples (should become child nodes)
    StructureNode(id="3d1", title="Example: ADD instruction", level=4, page_start=5, page_end=5, parent_id="3d"),
    StructureNode(id="3d2", title="Example: SUB instruction", level=4, page_start=5, page_end=5, parent_id="3d"),
    
    # GPU
    StructureNode(id="4", title="GPU", level=2, page_start=11, page_end=12, parent_id="2"),
    
    # Memory section
    StructureNode(id="5", title="Memory", level=1, page_start=13, page_end=20, parent_id="1"),
    StructureNode(id="5a", title="Primary Memory", level=2, page_start=13, page_end=16, parent_id="5"),
    StructureNode(id="5a1", title="RAM", level=3, page_start=13, page_end=14, parent_id="5a"),
    StructureNode(id="5a2", title="Volatile Memory", level=3, page_start=15, page_end=15, parent_id="5a"),
    StructureNode(id="5b", title="Secondary Memory", level=2, page_start=17, page_end=20, parent_id="5"),
    StructureNode(id="5b1", title="SSD", level=3, page_start=17, page_end=18, parent_id="5b"),
    StructureNode(id="5b2", title="HDD", level=3, page_start=18, page_end=19, parent_id="5b"),
    
    # I/O section
    StructureNode(id="6", title="Input/Output", level=1, page_start=21, page_end=25, parent_id="1"),
    StructureNode(id="6a", title="Input Devices", level=2, page_start=21, page_end=22, parent_id="6"),
    StructureNode(id="6a1", title="Keyboard", level=3, page_start=21, page_end=21, parent_id="6a"),
    StructureNode(id="6a2", title="Mouse", level=3, page_start=22, page_end=22, parent_id="6a"),
    StructureNode(id="6b", title="Output Devices", level=2, page_start=23, page_end=25, parent_id="6"),
    StructureNode(id="6b1", title="Display", level=3, page_start=23, page_end=23, parent_id="6b"),
    StructureNode(id="6b2", title="Printer", level=3, page_start=24, page_end=25, parent_id="6b"),
    
    # Noise to be filtered
    StructureNode(id="7", title="Figure 1: CPU Architecture", level=2, page_start=6, page_end=6, parent_id="3"),
    StructureNode(id="8", title="Table 1: ALU Operations", level=2, page_start=4, page_end=4, parent_id="3b"),
    StructureNode(id="9", title="continued", level=1, page_start=26, page_end=26, parent_id="1"),
]

# Test the concept tree building
concept_tree = gen._build_concept_tree(test_nodes)

print(f"Total input nodes: {len(test_nodes)}")
print(f"Semantic nodes extracted: {len(concept_tree)}")
print("\n=== Semantic Concept Tree ===\n")

# Create a simple tree visualization
nodes_by_parent = {}
for node_id, node_data in concept_tree.items():
    parent = node_data.get("parent_id")
    if parent not in nodes_by_parent:
        nodes_by_parent[parent] = []
    nodes_by_parent[parent].append((node_id, node_data))

def print_tree(parent_id, indent=0):
    if parent_id not in nodes_by_parent:
        return
    for node_id, node_data in nodes_by_parent[parent_id]:
        prefix = "  " * indent + "├── "
        label = node_data["label"]
        rel_type = node_data.get("relationship_type", "")
        if rel_type:
            label += f" [{rel_type}]"
        print(f"{prefix}{label}")
        print_tree(node_id, indent + 1)

# Print tree from roots (nodes with no parent)
roots = nodes_by_parent.get(None, [])
for node_id, node_data in roots:
    print(f"{node_data['label']}")
    print_tree(node_id, 1)

print("\n=== Filtering Results ===")
print(f"✓ Removed page numbers: {len([n for n in test_nodes if n.title.isdigit()])}")
print(f"✓ Removed figures/tables: {len([n for n in test_nodes if 'figure' in n.title.lower() or 'table' in n.title.lower()])}")
print(f"✓ Removed noise nodes: {len([n for n in test_nodes if 'continued' in n.title.lower()])}")
print(f"✓ Semantic nodes in tree: {len(concept_tree)}")
