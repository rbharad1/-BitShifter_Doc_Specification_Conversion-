"""Server-rendered web console for compiler runs."""

from __future__ import annotations


def render_console_html() -> str:
    """Return the single-page Hardware Specification Compiler console."""

    return _HTML


_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hardware Specification Compiler</title>
  <style>
    :root {
      --ink: #17211d;
      --muted: #5a675f;
      --line: #cfd8d2;
      --panel: #f8faf7;
      --panel-strong: #edf2ee;
      --field: #ffffff;
      --accent: #0f766e;
      --accent-strong: #0b4f4a;
      --warn: #a15c00;
      --error: #a33434;
      --shadow: 0 18px 42px rgba(23, 33, 29, 0.12);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: var(--ink);
      font-family: "IBM Plex Sans", "Aptos", "Segoe UI", sans-serif;
      background:
        linear-gradient(90deg, rgba(15, 118, 110, 0.08) 1px, transparent 1px),
        linear-gradient(0deg, rgba(15, 118, 110, 0.06) 1px, transparent 1px),
        linear-gradient(135deg, #f6f7f0 0%, #e8f0eb 48%, #f8faf7 100%);
      background-size: 28px 28px, 28px 28px, auto;
      min-height: 100vh;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 24px;
      padding: 22px 28px 14px;
      border-bottom: 1px solid rgba(23, 33, 29, 0.12);
      background: rgba(248, 250, 247, 0.88);
      backdrop-filter: blur(12px);
      position: sticky;
      top: 0;
      z-index: 5;
    }
    h1 {
      font-family: "IBM Plex Mono", "Cascadia Mono", monospace;
      font-size: 20px;
      margin: 0;
      letter-spacing: 0;
    }
    .status-line {
      display: flex;
      align-items: center;
      gap: 10px;
      color: var(--muted);
      font-size: 13px;
      min-height: 28px;
    }
    .status-dot {
      width: 10px;
      height: 10px;
      border-radius: 999px;
      background: var(--accent);
      box-shadow: 0 0 0 4px rgba(15, 118, 110, 0.12);
    }
    main {
      display: grid;
      grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
      gap: 18px;
      padding: 18px;
      max-width: 1480px;
      margin: 0 auto;
    }
    aside, .workspace {
      background: rgba(248, 250, 247, 0.94);
      border: 1px solid rgba(23, 33, 29, 0.12);
      box-shadow: var(--shadow);
    }
    aside {
      min-height: calc(100vh - 104px);
      padding: 16px;
      display: grid;
      align-content: start;
      gap: 16px;
    }
    .workspace { min-height: calc(100vh - 104px); }
    .panel {
      border: 1px solid var(--line);
      background: var(--panel);
      padding: 14px;
    }
    .panel h2, .view h2 {
      font-size: 14px;
      margin: 0 0 10px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    form { display: grid; gap: 10px; }
    input[type="file"], select {
      width: 100%;
      border: 1px solid var(--line);
      background: var(--field);
      padding: 10px;
      color: var(--ink);
      font: inherit;
    }
    button, .download-link {
      min-height: 36px;
      border: 1px solid var(--accent-strong);
      background: var(--accent);
      color: white;
      font: inherit;
      font-weight: 650;
      padding: 8px 12px;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }
    button.secondary {
      color: var(--accent-strong);
      background: transparent;
    }
    .run-list {
      display: grid;
      gap: 8px;
      max-height: 340px;
      overflow: auto;
    }
    .run-item {
      border: 1px solid var(--line);
      background: var(--field);
      padding: 10px;
      cursor: pointer;
      text-align: left;
    }
    .run-item.active { border-color: var(--accent); background: #e4f3ee; }
    .run-item strong { display: block; font-size: 12px; overflow-wrap: anywhere; }
    .run-item span { color: var(--muted); font-size: 12px; }
    .tabs {
      display: flex;
      gap: 6px;
      overflow-x: auto;
      border-bottom: 1px solid var(--line);
      padding: 10px;
      background: var(--panel-strong);
    }
    .tab {
      color: var(--ink);
      background: var(--field);
      border: 1px solid var(--line);
      white-space: nowrap;
    }
    .tab.active { color: white; background: var(--accent-strong); }
    .view { display: none; padding: 16px; }
    .view.active { display: block; }
    .grid-two {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
    }
    .metric-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    .metric {
      background: var(--field);
      border: 1px solid var(--line);
      padding: 12px;
    }
    .metric strong { display: block; font-size: 22px; }
    .metric span { color: var(--muted); font-size: 12px; }
    pre {
      margin: 0;
      padding: 14px;
      background: #101815;
      color: #d9efe6;
      overflow: auto;
      min-height: 180px;
      max-height: 560px;
      font-family: "IBM Plex Mono", "Cascadia Mono", monospace;
      font-size: 12px;
      line-height: 1.5;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      background: var(--field);
    }
    th, td {
      text-align: left;
      vertical-align: top;
      border-bottom: 1px solid var(--line);
      padding: 9px;
      font-size: 13px;
    }
    th { color: var(--muted); font-weight: 700; }
    td { overflow-wrap: anywhere; }
    .artifact-list { display: flex; flex-wrap: wrap; gap: 8px; }
    .download-link { min-height: 32px; font-size: 12px; }
    .empty { color: var(--muted); padding: 12px; border: 1px dashed var(--line); }
    .error { color: var(--error); }
    .warning { color: var(--warn); }
    @media (max-width: 920px) {
      header { align-items: flex-start; flex-direction: column; }
      main { grid-template-columns: 1fr; }
      aside, .workspace { min-height: auto; }
      .grid-two, .metric-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Hardware Specification Compiler</h1>
    <div class="status-line">
      <span class="status-dot"></span><span id="statusText">Ready</span>
    </div>
  </header>
  <main>
    <aside>
      <section class="panel">
        <h2>Upload</h2>
        <form id="uploadForm">
          <input id="fileInput" name="file" type="file" accept=".pdf,.docx,.txt" required>
          <button type="submit">Compile</button>
        </form>
      </section>
      <section class="panel">
        <h2>Progress</h2>
        <div id="progressPanel" class="empty">No active run.</div>
      </section>
      <section class="panel">
        <h2>Runs</h2>
        <button class="secondary" id="refreshRuns" type="button">Refresh</button>
        <div id="runList" class="run-list"></div>
      </section>
    </aside>
    <section class="workspace">
      <nav class="tabs" aria-label="Run views">
        <button class="tab active" data-view="summary" type="button">Summary</button>
        <button class="tab" data-view="hierarchy" type="button">Hierarchy</button>
        <button class="tab" data-view="entities" type="button">Entities</button>
        <button class="tab" data-view="relationships" type="button">Relationships</button>
        <button class="tab" data-view="evidence" type="button">Evidence</button>
        <button class="tab" data-view="json" type="button">JSON</button>
        <button class="tab" data-view="markdown" type="button">Markdown</button>
        <button class="tab" data-view="diagrams" type="button">Diagrams</button>
        <button class="tab" data-view="validation" type="button">Validation</button>
        <button class="tab" data-view="downloads" type="button">Downloads</button>
      </nav>
      <section id="summary" class="view active">
        <h2>Summary</h2><div id="summaryView" class="empty">Select a run.</div>
      </section>
      <section id="hierarchy" class="view">
        <h2>Hierarchy</h2><div id="hierarchyView"></div>
      </section>
      <section id="entities" class="view">
        <h2>Entities</h2><div id="entitiesView"></div>
      </section>
      <section id="relationships" class="view">
        <h2>Relationships</h2><div id="relationshipsView"></div>
      </section>
      <section id="evidence" class="view">
        <h2>Evidence</h2><div id="evidenceView"></div>
      </section>
      <section id="json" class="view"><h2>JSON</h2><pre id="jsonView"></pre></section>
      <section id="markdown" class="view">
        <h2>Markdown</h2><pre id="markdownView"></pre>
      </section>
      <section id="diagrams" class="view">
        <h2>Diagrams</h2><div id="diagramsView" class="grid-two"></div>
      </section>
      <section id="validation" class="view">
        <h2>Validation</h2><div id="validationView"></div>
      </section>
      <section id="downloads" class="view">
        <h2>Downloads</h2><div id="downloadsView" class="artifact-list"></div>
      </section>
    </section>
  </main>
  <script>
    const state = { runs: [], selectedRun: null, ir: null, validation: null };
    const statusText = document.querySelector('#statusText');
    const progressPanel = document.querySelector('#progressPanel');

    document.querySelectorAll('.tab').forEach((tab) => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach((item) => item.classList.remove('active'));
        document.querySelectorAll('.view').forEach((view) => view.classList.remove('active'));
        tab.classList.add('active');
        document.querySelector(`#${tab.dataset.view}`).classList.add('active');
      });
    });

    document.querySelector('#refreshRuns').addEventListener('click', refreshRuns);
    document.querySelector('#uploadForm').addEventListener('submit', async (event) => {
      event.preventDefault();
      const file = document.querySelector('#fileInput').files[0];
      if (!file) return;
      const body = new FormData();
      body.append('file', file);
      setStatus('Compiling uploaded specification');
      progressPanel.textContent = 'INGEST_DOCUMENT';
      const response = await fetch('/api/v1/compile', { method: 'POST', body });
      if (!response.ok) {
        setStatus(`Upload failed: ${response.status}`);
        progressPanel.textContent = await response.text();
        return;
      }
      const run = await response.json();
      progressPanel.textContent = `${run.status} ${run.run_id}`;
      await refreshRuns(run.run_id);
      setStatus('Compilation artifacts ready');
    });

    async function refreshRuns(selectRunId = null) {
      const response = await fetch('/api/v1/runs');
      state.runs = response.ok ? await response.json() : [];
      renderRunList();
      const runId = selectRunId || state.selectedRun?.run_id || state.runs.at(-1)?.run_id;
      if (runId) await selectRun(runId);
    }

    function renderRunList() {
      const runList = document.querySelector('#runList');
      runList.innerHTML = '';
      if (!state.runs.length) {
        runList.innerHTML = '<div class="empty">No runs indexed.</div>';
        return;
      }
      state.runs.slice().reverse().forEach((run) => {
        const item = document.createElement('button');
        item.className = `run-item ${state.selectedRun?.run_id === run.run_id ? 'active' : ''}`;
        item.type = 'button';
        item.innerHTML = `<strong>${run.run_id}</strong><span>${run.status}</span>`;
        item.addEventListener('click', () => selectRun(run.run_id));
        runList.appendChild(item);
      });
    }

    async function selectRun(runId) {
      const response = await fetch(`/api/v1/runs/${runId}`);
      if (!response.ok) return;
      state.selectedRun = await response.json();
      state.ir = await artifactJson('hardware_spec.json');
      state.validation = await artifactJson('validation_report.json');
      renderRunList();
      renderViews();
    }

    async function artifactText(path) {
      const runId = state.selectedRun?.run_id;
      if (!runId) return '';
      const response = await fetch(`/api/v1/runs/${runId}/artifacts/${path}`);
      return response.ok ? response.text() : '';
    }

    async function artifactJson(path) {
      const text = await artifactText(path);
      return text ? JSON.parse(text) : null;
    }

    async function renderViews() {
      const ir = state.ir || {};
      const run = state.selectedRun;
      const counts = {
        sections: ir.sections?.length || 0,
        entities: ir.entities?.length || 0,
        relationships: ir.relationships?.length || 0,
        issues: state.validation?.issue_count || 0,
      };
      document.querySelector('#summaryView').innerHTML = `
        <div class="metric-grid">
          ${metric(counts.sections, 'Sections')}${metric(counts.entities, 'Entities')}
          ${metric(counts.relationships, 'Relationships')}${metric(counts.issues, 'Issues')}
        </div>
        <table><tbody>
          <tr><th>Run</th><td>${escapeHtml(run.run_id)}</td></tr>
          <tr><th>Status</th><td>${escapeHtml(run.status)}</td></tr>
          <tr><th>Output</th><td>${escapeHtml(run.output_directory)}</td></tr>
        </tbody></table>`;
      table('#hierarchyView', ['Level', 'Title', 'Source'], (ir.sections || []).map((section) => [
        section.level, section.title, sourceRefs(section.source_refs || [])
      ]));
      table(
        '#entitiesView',
        ['ID', 'Type', 'Name', 'Evidence'],
        (ir.entities || []).map((entity) => [
          entity.id, entity.type, entity.name, sourceRefs(entity.source_refs || [])
        ])
      );
      table(
        '#relationshipsView',
        ['ID', 'Source', 'Relation', 'Target'],
        (ir.relationships || []).map((relationship) => [
          relationship.id, relationship.source_id, relationship.relation_type,
          relationship.target_id
        ])
      );
      table('#evidenceView', ['Fact', 'Evidence'], evidenceRows(ir));
      document.querySelector('#jsonView').textContent = JSON.stringify(ir, null, 2);
      document.querySelector('#markdownView').textContent = await artifactText(
        'structured_markdown.md'
      );
      renderDiagrams(ir);
      table(
        '#validationView',
        ['Severity', 'Code', 'Message'],
        (ir.validation_issues || []).map((issue) => [
          issue.severity, issue.code, issue.message
        ])
      );
      renderDownloads(run);
    }

    async function renderDiagrams(ir) {
      const container = document.querySelector('#diagramsView');
      container.innerHTML = '';
      const diagrams = ir.diagrams || [];
      if (!diagrams.length) {
        container.innerHTML = '<div class="empty">No diagrams generated.</div>';
        return;
      }
      for (const diagram of diagrams) {
        const mermaid = await artifactText(`diagrams/${diagram.id}.mmd`);
        const panel = document.createElement('div');
        panel.className = 'panel';
        panel.innerHTML = `<h2>${escapeHtml(diagram.title)}</h2><pre>${escapeHtml(mermaid)}</pre>`;
        container.appendChild(panel);
      }
    }

    function renderDownloads(run) {
      const container = document.querySelector('#downloadsView');
      container.innerHTML = '';
      run.artifacts.forEach((artifact) => {
        const link = document.createElement('a');
        link.className = 'download-link';
        link.href = `/api/v1/runs/${run.run_id}/artifacts/${artifact}`;
        link.textContent = artifact;
        container.appendChild(link);
      });
    }

    function table(selector, headings, rows) {
      const container = document.querySelector(selector);
      if (!rows.length) {
        container.innerHTML = '<div class="empty">No records.</div>';
        return;
      }
      const header = headings.map((heading) => `<th>${heading}</th>`).join('');
      const body = rows.map((row) => {
        const cells = row.map((cell) => `<td>${escapeHtml(String(cell || ''))}</td>`).join('');
        return `<tr>${cells}</tr>`;
      }).join('');
      container.innerHTML = `<table><thead><tr>${header}</tr></thead>`
        + `<tbody>${body}</tbody></table>`;
    }

    function evidenceRows(ir) {
      return [
        ...(ir.entities || []).map((entity) => [entity.name, sourceRefs(entity.source_refs || [])]),
        ...(ir.relationships || []).map((relationship) => [
          relationship.id, sourceRefs(relationship.source_refs || [])
        ]),
        ...(ir.requirements || []).map((requirement) => [
          requirement.id, sourceRefs(requirement.source_refs || [])
        ]),
      ];
    }

    function sourceRefs(refs) {
      return refs.map((ref) => {
        const line = ref.line_start ? ` line ${ref.line_start}` : '';
        return `${ref.document_id}${line}: ${ref.evidence_text}`;
      }).join('; ');
    }

    function metric(value, label) {
      return `<div class="metric"><strong>${value}</strong><span>${label}</span></div>`;
    }

    function setStatus(text) { statusText.textContent = text; }
    function escapeHtml(value) {
      const replacements = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };
      return value.replace(/[&<>"]/g, (character) => replacements[character]);
    }

    refreshRuns();
  </script>
</body>
</html>
"""
