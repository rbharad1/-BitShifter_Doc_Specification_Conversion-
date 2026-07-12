#!/usr/bin/env python3
"""Test script to verify Mermaid knowledge graph generation."""

import requests
import json
from pathlib import Path
import time

# Check if a test PDF exists
test_pdfs = list(Path('Parsing Document').glob('*.pdf'))
if not test_pdfs:
    print('ERROR: No test PDFs found in Parsing Document/')
    exit(1)

pdf_path = test_pdfs[0]
print(f'Testing with: {pdf_path}')

# Upload PDF
with open(pdf_path, 'rb') as f:
    files = {'file': f}
    response = requests.post(
        'http://127.0.0.1:8000/api/v1/compile/async',
        files=files,
        timeout=60
    )
    
print(f'Upload status: {response.status_code}')
if response.status_code != 200:
    print(f'Error: {response.text}')
    exit(1)

result = response.json()
job_id = result.get('job_id')
print(f'Job ID: {job_id}')

# Poll for completion
max_attempts = 120
for attempt in range(max_attempts):
    status_response = requests.get(
        f'http://127.0.0.1:8000/api/v1/jobs/{job_id}/status',
        timeout=30
    )
    
    if status_response.status_code != 200:
        print(f'Status check failed: {status_response.text}')
        exit(1)
    
    status_data = status_response.json()
    state = status_data.get('state')
    print(f'Attempt {attempt+1}/{max_attempts}: State = {state}')
    
    if state in ['SUCCEEDED', 'FAILED', 'CANCELLED']:
        break
    
    time.sleep(2)

# Get outputs
if state == 'SUCCEEDED':
    outputs_response = requests.get(
        f'http://127.0.0.1:8000/api/v1/jobs/{job_id}/outputs',
        timeout=30
    )
    
    if outputs_response.status_code == 200:
        outputs = outputs_response.json()
        
        # Check for Mermaid knowledge graph
        if 'mermaid' in outputs:
            mermaid_data = outputs['mermaid']
            if 'knowledge_graph' in mermaid_data:
                kg = mermaid_data['knowledge_graph']
                print('\n=== Mermaid Knowledge Graph ===')
                print(kg)
                
                # Verify it uses flowchart TD and has hierarchical structure
                if 'flowchart TD' in kg:
                    print('\n✓ Uses flowchart TD format')
                if '-->' in kg:
                    print('✓ Has parent-child relationships')
                if 'graph TD' in kg:
                    print('✗ WARNING: Still using old graph TD format')
            else:
                print('ERROR: No knowledge_graph in mermaid output')
        else:
            print('ERROR: No mermaid in outputs')
    else:
        print(f'Failed to get outputs: {outputs_response.text}')
else:
    print(f'Job did not succeed. Final state: {state}')
    if 'error' in status_data:
        print(f'Error: {status_data["error"]}')
