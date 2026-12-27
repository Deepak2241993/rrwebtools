const form = document.getElementById('toolForm');
const root = document.getElementById('pdfEditor');
const fileInput = document.getElementById('toolFile');
const status = document.getElementById('toolStatus');
const pageElement = document.getElementById('editorPage');
const canvas = document.getElementById('editorCanvas');
const layer = document.getElementById('editorLayer');
const panel = document.getElementById('editorPanel');
const textInput = document.getElementById('editorText');
const sizeInput = document.getElementById('editorSize');
const colorInput = document.getElementById('editorColor');
const colorToggle = document.getElementById('editorColorToggle');
const colorSample = document.getElementById('editorColorSample');
const palette = document.getElementById('editorPalette');
const hexInput = document.getElementById('editorHex');
const previous = document.getElementById('editorPrev');
const next = document.getElementById('editorNext');
const addMode = document.getElementById('editorAddMode');
const editMode = document.getElementById('editorEditMode');
const imageMode = document.getElementById('editorImageMode');
const tableMode = document.getElementById('editorTableMode');
const objectsMode = document.getElementById('editorObjectsMode');
const imageOptions = document.getElementById('editorImageOptions');
const tableOptions = document.getElementById('editorTableOptions');
const imageFile = document.getElementById('editorImageFile');
const rowsInput = document.getElementById('editorRows');
const colsInput = document.getElementById('editorCols');
const cellsElement = document.getElementById('editorCells');
const borderInput = document.getElementById('editorBorder');
const backgroundInput = document.getElementById('editorBackground');
const deleteObject = document.getElementById('editorDeleteObject');
const label = document.getElementById('editorPageLabel');
const hint = document.getElementById('editorHint');
let pdf = null, viewport = null, spans = [], pageNumber = 1, mode = 'add';
let changes = new Map(), selected = null, drag = null, ghost = null, loadId = 0, boxId = 0;
let baseCanvas = null, renderedPreview = false, previewTimer = null, previewController = null, previewVersion = 0;
let images = [], tables = [], objectFiles = new Map(), objectDrag = null;

function isObject(change) { return /^(image|table)_/.test(change.type); }
function isImage(change) { return change.type.startsWith('image_'); }

function changed(change) {
  if (isObject(change)) {
    if (!change.original) return true;
    return Boolean(change.deleted || change.image_key || JSON.stringify(change.rect) !== JSON.stringify(change.original.rect) ||
      JSON.stringify(change.cells) !== JSON.stringify(change.original.cells) ||
      change.font_size !== change.original.font_size || change.color !== change.original.color ||
      change.border !== change.original.border || change.background !== change.original.background);
  }
  const original = change.original;
  return !original || change.text !== original.text || change.font_size !== original.font_size || change.color !== original.color;
}
function showColor(value) {
  colorInput.value = value; colorSample.style.backgroundColor = value; hexInput.value = value;
}
function closePalette() {
  palette.hidden = true; colorToggle.setAttribute('aria-expanded', 'false');
}
function applyColor(value) {
  if (!/^#[0-9a-f]{6}$/i.test(value)) { hexInput.setCustomValidity('Enter a color like #3366ff.'); hexInput.reportValidity(); return; }
  hexInput.setCustomValidity(''); showColor(value.toLowerCase()); closePalette();
  colorInput.dispatchEvent(new Event('input', { bubbles: true }));
}
['#000000','#ffffff','#555555','#999999','#e53935','#ff7043','#f9a825','#43a047',
  '#00897b','#1e88e5','#3949ab','#8e24aa','#d81b60','#795548'].forEach(color => {
  const swatch = document.createElement('button'); swatch.type = 'button';
  swatch.className = 'pdf-editor-swatch'; swatch.style.backgroundColor = color;
  swatch.title = color; swatch.setAttribute('aria-label', 'Choose ' + color);
  swatch.addEventListener('click', () => applyColor(color));
  document.getElementById('editorSwatches').append(swatch);
});
colorToggle.addEventListener('click', () => {
  if (!palette.hidden) closePalette();
  else { palette.hidden = false; colorToggle.setAttribute('aria-expanded', 'true'); hexInput.value = colorInput.value; }
});
document.getElementById('editorApplyColor').addEventListener('click', () => applyColor(hexInput.value.trim()));
hexInput.addEventListener('input', () => hexInput.setCustomValidity(''));
document.addEventListener('pointerdown', event => {
  if (!event.target.closest('.pdf-editor-color-control')) closePalette();
});
document.addEventListener('keydown', event => { if (event.key === 'Escape') closePalette(); });

function setMode(value) {
  mode = value;
  [[addMode,'add'],[editMode,'edit'],[imageMode,'image'],[tableMode,'table'],[objectsMode,'objects']]
    .forEach(([button, name]) => button.setAttribute('aria-pressed', String(value === name)));
  hint.textContent = value === 'add' ? 'Drag on the page to draw a text box.' :
    value === 'edit' ? 'Click a text span to replace it.' : value === 'objects' ?
    'Click an image or detected table to edit it.' : 'Drag on the page to place the ' + value + '.';
  drawLayer();
}
addMode.addEventListener('click', () => setMode('add'));
editMode.addEventListener('click', () => setMode('edit'));
imageMode.addEventListener('click', () => setMode('image'));
tableMode.addEventListener('click', () => setMode('table'));
objectsMode.addEventListener('click', () => setMode('objects'));

function transformPoint(x, y, inverse = false) {
  const [a, b, c, d, e, f] = viewport.transform;
  if (!inverse) return [a * x + c * y + e, b * x + d * y + f];
  const determinant = a * d - b * c;
  return [(d * (x - e) - c * (y - f)) / determinant,
    (-b * (x - e) + a * (y - f)) / determinant];
}
function transformBounds(x1, y1, x2, y2, inverse = false) {
  const points = [[x1, y1], [x1, y2], [x2, y1], [x2, y2]]
    .map(([x, y]) => transformPoint(x, y, inverse));
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}
function screenRect(rect) {
  const [left, top, right, bottom] = transformBounds(...rect);
  return { left, top, width: right - left, height: bottom - top };
}
function place(element, r) {
  Object.assign(element.style, { left: r.left + 'px', top: r.top + 'px',
    width: r.width + 'px', height: r.height + 'px' });
}
function pdfRect(r) {
  return transformBounds(r.left, r.top, r.left + r.width, r.top + r.height, true);
}
function drawCells(change) {
  cellsElement.replaceChildren();
  if (!change?.cells) return;
  cellsElement.style.gridTemplateColumns = 'repeat(' + change.cells[0].length + ', minmax(65px, 1fr))';
  change.cells.forEach((row, r) => row.forEach((value, c) => {
    const input = document.createElement('input'); input.type = 'text'; input.value = value;
    input.setAttribute('aria-label', 'Row ' + (r+1) + ', column ' + (c+1));
    input.addEventListener('input', () => { change.cells[r][c] = input.value; queuePreview(); });
    cellsElement.append(input);
  }));
}
function selectChange(id) {
  selected = id;
  const change = changes.get(id);
  panel.hidden = !change;
  closePalette();
  if (change) {
    const object = isObject(change), image = object && isImage(change);
    document.getElementById('editorTextLabel').hidden = object;
    document.getElementById('editorSizeLabel').hidden = image;
    document.querySelector('.pdf-editor-color-control').hidden = image;
    imageOptions.hidden = !image; tableOptions.hidden = !object || image;
    deleteObject.hidden = !object || !change.original;
    deleteObject.textContent = change.deleted ? 'Restore object' : 'Delete object';
    textInput.value = change.text || '';
    sizeInput.value = Math.round((change.font_size || 12) * 100) / 100;
    showColor(change.color || '#000000');
    if (image) imageFile.value = '';
    if (object && !image) {
      rowsInput.value = change.cells.length; colsInput.value = change.cells[0].length;
      borderInput.value = change.border; backgroundInput.value = change.background;
      drawCells(change);
    }
  }
  drawLayer();
}
function drawLayer() {
  layer.replaceChildren();
  if (!viewport) return;
  if (mode === 'objects') {
    const objects = [
      ...(images[pageNumber - 1] || []).map((item, index) => ({ item, index, type: 'image' })),
      ...(tables[pageNumber - 1] || []).map((item, index) => ({ item, index, type: 'table' }))
    ];
    objects.forEach(({item, index, type}) => {
      const id = type + '-' + pageNumber + '-' + index;
      if (changes.has(id)) return;
      const button = document.createElement('button'); button.type = 'button';
      button.className = 'pdf-editor-object-hit'; button.title = 'Edit ' + type;
      button.setAttribute('aria-label', 'Edit ' + type);
      place(button, screenRect(item.rect));
      button.addEventListener('pointerdown', e => e.stopPropagation());
      button.addEventListener('click', () => {
        const cells = type === 'table' ? normalizeCells(item.cells) : undefined;
        const change = { ...item, page: pageNumber, type: type + '_edit', original_rect: [...item.rect],
          ...(type === 'table' ? { cells, font_size: 10, color: '#000000', border: '#555555', background: '#ffffff' } : {}) };
        change.original = JSON.parse(JSON.stringify(change));
        changes.set(id, change); selectChange(id);
      });
      layer.append(button);
    });
  }
  if (mode === 'edit') (spans[pageNumber - 1] || []).forEach((span, index) => {
    const id = 'span-' + pageNumber + '-' + index;
    if (changes.has(id)) return;
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'pdf-editor-span';
    button.title = span.text; button.setAttribute('aria-label', 'Edit: ' + span.text);
    place(button, screenRect(span.rect));
    button.addEventListener('pointerdown', e => e.stopPropagation());
    button.addEventListener('click', () => {
      changes.set(id, { ...span, page: pageNumber, type: 'replace', original: { ...span } });
      selectChange(id); textInput.focus(); textInput.select();
    });
    layer.append(button);
  });
  for (const [id, change] of changes) {
    if (change.page !== pageNumber) continue;
    if (isObject(change)) {
      const box = document.createElement('div');
      box.className = 'pdf-editor-object-box' + (id === selected ? ' is-selected' : '') + (change.deleted ? ' is-deleted' : '');
      place(box, screenRect(change.rect));
      if (!change.deleted && !renderedPreview && objectFiles.has(id)) {
        box.style.backgroundImage = 'url("' + objectFiles.get(id).url + '")';
      } else if (!renderedPreview && change.cells && changed(change)) {
        const grid = document.createElement('div'); grid.className = 'pdf-editor-table-preview';
        grid.style.gridTemplateColumns = 'repeat(' + change.cells[0].length + ', 1fr)';
        change.cells.flat().forEach(value => { const cell = document.createElement('span'); cell.textContent = value; grid.append(cell); });
        box.append(grid);
      }
      box.addEventListener('pointerdown', event => {
        if (change.deleted) { event.stopPropagation(); selectChange(id); }
        else startObjectDrag(event, id, false);
      });
      if (id === selected && !change.deleted) {
        const handle = document.createElement('span'); handle.className = 'pdf-editor-resize-handle';
        handle.title = 'Resize'; handle.addEventListener('pointerdown', event => startObjectDrag(event, id, true));
        box.append(handle);
      }
      layer.append(box);
      continue;
    }
    const box = document.createElement('div');
    box.tabIndex = 0; box.setAttribute('role', 'button');
    box.className = 'pdf-editor-box' + (id === selected ? ' is-selected' : '') +
      (change.type === 'replace' ? ' is-replacement' : '') +
      (renderedPreview || !changed(change) ? ' is-rendered' : '');
    box.textContent = change.text || ' '; box.style.color = change.color;
    box.style.fontSize = change.font_size * viewport.scale + 'px';
    place(box, screenRect(change.rect));
    box.addEventListener('pointerdown', e => e.stopPropagation());
    box.addEventListener('click', () => selectChange(id));
    box.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); selectChange(id); } });
    layer.append(box);
  }
}
function normalizeCells(rows) {
  if (!rows?.length) return [['']];
  const width = Math.max(1, ...rows.map(row => row.length));
  return rows.map(row => Array.from({length: width}, (_, i) => String(row[i] ?? '')));
}
function startObjectDrag(event, id, resize) {
  if (event.button !== 0) return;
  event.preventDefault(); event.stopPropagation();
  ++previewVersion; clearTimeout(previewTimer); previewController?.abort();
  const change = changes.get(id), rect = screenRect(change.rect);
  selectChange(id);
  objectDrag = { id, resize, start: pointerPosition(event), rect };
  layer.setPointerCapture(event.pointerId);
}
function appendEdits(body, edits) {
  body.set('edits', JSON.stringify(edits.map(edit => {
    const { original, ...payload } = edit;
    return payload;
  })));
  for (const [id, file] of objectFiles) {
    if (edits.includes(changes.get(id))) body.set('editor_image_' + id, file.file, file.file.name);
  }
}
function queuePreview() {
  const version = ++previewVersion;
  clearTimeout(previewTimer); previewController?.abort();
  renderedPreview = false;
  if (baseCanvas) canvas.getContext('2d').drawImage(baseCanvas, 0, 0, canvas.width, canvas.height);
  drawLayer();
  const edits = [...changes.values()].filter(change => change.page === pageNumber && changed(change));
  if (!baseCanvas || !edits.length || edits.some(edit =>
    (edit.type !== 'image_add' && edit.type !== 'image_edit' && (!Number.isFinite(edit.font_size) || edit.font_size < 5 || edit.font_size > 100)) ||
    (edit.type === 'add' && !edit.text.trim()) || (edit.type === 'image_add' && !edit.image_key))) return;
  previewTimer = setTimeout(async () => {
    const controller = new AbortController(); previewController = controller;
    const body = new FormData(); body.append('file', fileInput.files[0]);
    appendEdits(body, edits); body.append('page', String(pageNumber));
    body.append('scale', String(viewport.scale * (window.devicePixelRatio || 1)));
    try {
      const response = await fetch(root.dataset.preview, { method: 'POST', body, signal: controller.signal });
      if (!response.ok) throw new Error((await response.json()).message || 'Could not render preview.');
      const bitmap = await createImageBitmap(await response.blob());
      if (version === previewVersion) {
        canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        renderedPreview = true; drawLayer();
      }
      bitmap.close();
    } catch (error) {
      if (error.name !== 'AbortError' && version === previewVersion) status.textContent = error.message;
    }
  }, 650);
}
async function renderPage() {
  if (!pdf) return;
  previous.disabled = next.disabled = true;
  const page = await pdf.getPage(pageNumber);
  const scale = Math.min(1.5, Math.max(0.5, (root.querySelector('.pdf-editor-scroll').clientWidth - 24) /
    page.getViewport({ scale: 1 }).width));
  viewport = page.getViewport({ scale });
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.floor(viewport.width * ratio); canvas.height = Math.floor(viewport.height * ratio);
  canvas.style.width = viewport.width + 'px'; canvas.style.height = viewport.height + 'px';
  pageElement.style.width = viewport.width + 'px'; pageElement.style.height = viewport.height + 'px';
  pageElement.hidden = false;
  await page.render({ canvasContext: canvas.getContext('2d'), viewport,
    transform: ratio === 1 ? null : [ratio, 0, 0, ratio, 0, 0] }).promise;
  baseCanvas = document.createElement('canvas');
  baseCanvas.width = canvas.width; baseCanvas.height = canvas.height;
  baseCanvas.getContext('2d').drawImage(canvas, 0, 0);
  label.textContent = 'Page ' + pageNumber + ' / ' + pdf.numPages;
  previous.disabled = pageNumber <= 1; next.disabled = pageNumber >= pdf.numPages;
  queuePreview();
}
fileInput.addEventListener('change', async () => {
  const file = fileInput.files[0], id = ++loadId;
  ++previewVersion; clearTimeout(previewTimer); previewController?.abort(); baseCanvas = null;
  for (const file of objectFiles.values()) URL.revokeObjectURL(file.url);
  objectFiles.clear(); images = []; tables = [];
  pdf = null; viewport = null; spans = []; changes.clear(); pageNumber = 1;
  pageElement.hidden = true; label.textContent = 'Page 0 / 0'; selectChange(null);
  previous.disabled = next.disabled = true;
  if (!file) return;
  status.textContent = 'Loading preview…';
  try {
    const pdfjs = await import(form.dataset.pdfjs);
    pdfjs.GlobalWorkerOptions.workerSrc = form.dataset.worker;
    const body = new FormData(); body.append('file', file);
    const [loaded, response] = await Promise.all([
      pdfjs.getDocument({ data: await file.arrayBuffer() }).promise,
      fetch(root.dataset.inspect, { method: 'POST', body })
    ]);
    if (id !== loadId) return;
    if (!response.ok) throw new Error((await response.json()).message || 'Cannot inspect PDF.');
    const inspected = await response.json();
    spans = inspected.pages; images = inspected.images || []; tables = inspected.tables || []; pdf = loaded;
    await renderPage(); status.textContent = 'Preview ready.';
  } catch (error) { status.textContent = error.message || 'Cannot preview PDF.'; }
});
previous.addEventListener('click', async () => {
  if (pdf && pageNumber > 1) { pageNumber--; selectChange(null); await renderPage(); }
});
next.addEventListener('click', async () => {
  if (pdf && pageNumber < pdf.numPages) { pageNumber++; selectChange(null); await renderPage(); }
});
function pointerPosition(event) {
  const bounds = layer.getBoundingClientRect();
  return { x: Math.max(0, Math.min(bounds.width, event.clientX - bounds.left)),
    y: Math.max(0, Math.min(bounds.height, event.clientY - bounds.top)) };
}
function dragRect(point) {
  return { left: Math.min(drag.x, point.x), top: Math.min(drag.y, point.y),
    width: Math.abs(point.x - drag.x), height: Math.abs(point.y - drag.y) };
}
layer.addEventListener('pointerdown', event => {
  if (!['add','image','table'].includes(mode) || !viewport || event.button !== 0) return;
  drag = pointerPosition(event); layer.setPointerCapture(event.pointerId);
  ghost = document.createElement('div'); ghost.className = 'pdf-editor-ghost'; layer.append(ghost);
});
layer.addEventListener('pointermove', event => {
  if (objectDrag) {
    const point = pointerPosition(event), d = objectDrag, change = changes.get(d.id);
    const dx = point.x - d.start.x, dy = point.y - d.start.y;
    const r = d.resize ? { ...d.rect, width: Math.max(16, d.rect.width + dx), height: Math.max(16, d.rect.height + dy) } :
      { ...d.rect, left: d.rect.left + dx, top: d.rect.top + dy };
    if (d.resize) {
      r.width = Math.min(r.width, viewport.width - r.left); r.height = Math.min(r.height, viewport.height - r.top);
    } else {
      r.left = Math.max(0, Math.min(viewport.width - r.width, r.left));
      r.top = Math.max(0, Math.min(viewport.height - r.height, r.top));
    }
    change.rect = pdfRect(r); renderedPreview = false;
    if (baseCanvas) canvas.getContext('2d').drawImage(baseCanvas, 0, 0, canvas.width, canvas.height);
    drawLayer(); return;
  }
  if (drag) place(ghost, dragRect(pointerPosition(event)));
});
layer.addEventListener('pointerup', event => {
  if (objectDrag) { objectDrag = null; queuePreview(); return; }
  if (!drag) return;
  const rect = dragRect(pointerPosition(event)); drag = null; ghost?.remove(); ghost = null;
  if (rect.width < 25 || rect.height < 14) return;
  const id = 'add-' + (++boxId);
  const common = { page: pageNumber, rect: pdfRect(rect), font_size: 12, color: '#000000' };
  changes.set(id, mode === 'image' ? { ...common, type: 'image_add' } :
    mode === 'table' ? { ...common, type: 'table_add', cells: Array.from({length: 3}, () => ['', '', '']),
      border: '#555555', background: '#ffffff' } : { ...common, type: 'add', text: 'Text' });
  selectChange(id); queuePreview();
  if (mode === 'add') { textInput.focus(); textInput.select(); }
  else if (mode === 'image') imageFile.click();
  else rowsInput.focus();
});
layer.addEventListener('pointercancel', () => { drag = null; objectDrag = null; ghost?.remove(); ghost = null; queuePreview(); });
[textInput, sizeInput, colorInput].forEach(input => input.addEventListener('input', () => {
  const change = changes.get(selected);
  if (!change) return;
  if (!isObject(change)) change.text = textInput.value;
  change.font_size = Number(sizeInput.value); change.color = colorInput.value;
  queuePreview();
}));
imageFile.addEventListener('change', () => {
  const change = changes.get(selected), file = imageFile.files[0];
  if (!change || !isImage(change) || !file) return;
  if (objectFiles.has(selected)) URL.revokeObjectURL(objectFiles.get(selected).url);
  objectFiles.set(selected, { file, url: URL.createObjectURL(file) });
  change.image_key = 'editor_image_' + selected; queuePreview();
});
function updateTableSize() {
  const change = changes.get(selected);
  if (!change?.cells) return;
  const rows = Math.max(1, Math.min(40, Number(rowsInput.value) || 1));
  const cols = Math.max(1, Math.min(20, Number(colsInput.value) || 1));
  change.cells = Array.from({length: rows}, (_, r) =>
    Array.from({length: cols}, (_, c) => change.cells[r]?.[c] || ''));
  drawCells(change); queuePreview();
}
rowsInput.addEventListener('change', updateTableSize);
colsInput.addEventListener('change', updateTableSize);
[borderInput, backgroundInput].forEach(input => input.addEventListener('input', () => {
  const change = changes.get(selected);
  if (!change?.cells) return;
  change.border = borderInput.value; change.background = backgroundInput.value; queuePreview();
}));
deleteObject.addEventListener('click', () => {
  const change = changes.get(selected);
  if (!change?.original) return;
  change.deleted = !change.deleted; deleteObject.textContent = change.deleted ? 'Restore object' : 'Delete object';
  queuePreview();
});
document.getElementById('editorRemove').addEventListener('click', () => {
  if (objectFiles.has(selected)) { URL.revokeObjectURL(objectFiles.get(selected).url); objectFiles.delete(selected); }
  changes.delete(selected); selectChange(null); closePalette(); queuePreview();
});
form.addEventListener('submit', async event => {
  event.preventDefault();
  const edits = [...changes.values()].filter(changed);
  if (!pdf || !edits.length) { status.textContent = 'Draw a box or change existing text first.'; return; }
  if (edits.some(e => e.type !== 'image_add' && e.type !== 'image_edit' && (!Number.isFinite(e.font_size) || e.font_size < 5 || e.font_size > 100))) {
    status.textContent = 'Choose a font size from 5 to 100.'; return;
  }
  const body = new FormData(form); appendEdits(body, edits);
  status.textContent = 'Applying edits…';
  try {
    const response = await fetch(form.dataset.api, { method: 'POST', body });
    if (!response.ok) throw new Error((await response.json()).message || 'Could not edit PDF.');
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a'); link.href = url; link.download = 'edited.pdf'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    status.textContent = 'Edited PDF downloaded.';
  } catch (error) { status.textContent = error.message || 'Could not edit PDF.'; }
});
previous.disabled = next.disabled = true;
