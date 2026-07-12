#!/usr/bin/env python3
"""Test the semantic analysis functions."""

import sys
sys.path.insert(0, '.')

from app.output.generators import OutputGenerator
from app.schemas import StructureNode

# Create test generator
gen = OutputGenerator()

# Test noise filtering
print("=== Testing Noise Filtering ===")
test_nodes = [
    StructureNode(id="1", title="Computer Hardware", level=0, page_start=1, page_end=1, parent_id=None),
    StructureNode(id="2", title="1", level=1, page_start=2, page_end=2, parent_id="1"),  # Page number
    StructureNode(id="3", title="Processing", level=1, page_start=2, page_end=5, parent_id="1"),
    StructureNode(id="4", title="CPU", level=2, page_start=3, page_end=4, parent_id="3"),
    StructureNode(id="5", title="Figure 1: CPU Architecture", level=3, page_start=3, page_end=3, parent_id="4"),  # Artifact
    StructureNode(id="6", title="Registers", level=3, page_start=3, page_end=3, parent_id="4"),
]

semantic_nodes = gen._build_semantic_hierarchy(test_nodes)
print(f"Input: {len(test_nodes)} nodes")
print(f"Output: {len(semantic_nodes)} semantic nodes")
for node in semantic_nodes:
    print(f"  - {node.title} (level={node.level})")

# Test label normalization
print("\n=== Testing Label Normalization ===")
test_labels = [
    "Chapter 1: Introduction to Hardware",
    "2.3.1 Central Processing Unit",
    "CPU – The main processor of the computer",
    "Memory Components (Page 5)",
    "Arithmetic Logic Unit (ALU) (continued)",
]

for label in test_labels:
    normalized = gen._normalize_label(label)
    print(f"'{label}'")
    print(f"  → '{normalized}'")
