const form = document.getElementById('toolForm');
const fileInput = document.getElementById('toolFile');
const mode = document.getElementById('compressionMode');
const comparison = document.getElementById('compressComparison');
const status = document.getElementById('toolStatus');
const sizes = document.getElementById('compressSizes');
const pageLabel = document.getElementById('compressPage');
const prev = document.getElementById('compressPrev');
const next = document.getElementById('compressNext');
const zoom = document.getElementById('compressZoom');
const downloadButton = document.getElementById('compressDownload');
const canvases = [document.getElementById('compressOriginal'), document.getElementById('compressResult')];
let documents = [], resultBlob = null, pageNumber = 1, revision = 0, renderId = 0, tasks = [];

canvases.forEach((canvas, index) => {
  canvas.parentElement.addEventListener('scroll', () => {
    const source = canvas.parentElement, target = canvases[1 - index].parentElement;
    if (source === target) return;
    const x = source.scrollLeft / Math.max(1, source.scrollWidth - source.clientWidth);
    const y = source.scrollTop / Math.max(1, source.scrollHeight - source.clientHeight);
    const left = x * Math.max(0, target.scrollWidth - target.clientWidth);
    const top = y * Math.max(0, target.scrollHeight - target.clientHeight);
    if (Math.abs(target.scrollLeft - left) > 1) target.scrollLeft = left;
    if (Math.abs(target.scrollTop - top) > 1) target.scrollTop = top;
  });
});

function bytes(value) {
  return value < 1024 * 1024 ? (value / 1024).toFixed(1) + ' KB' : (value / 1048576).toFixed(2) + ' MB';
}
function clearComparison() {
  revision++; renderId++;
  tasks.forEach(task => task.cancel()); tasks = [];
  documents.forEach(doc => doc.destroy?.()); documents = [];
  resultBlob = null; comparison.hidden = true;
}
fileInput.addEventListener('change', clearComparison);
mode.addEventListener('change', clearComparison);

async function renderPages() {
  const id = ++renderId;
  tasks.forEach(task => task.cancel()); tasks = [];
  if (documents.length !== 2) return;
  prev.disabled = pageNumber <= 1; next.disabled = pageNumber >= documents[0].numPages;
  pageLabel.textContent = 'Page ' + pageNumber + ' / ' + documents[0].numPages;
  try {
    for (let i = 0; i < documents.length; i++) {
      const page = await documents[i].getPage(pageNumber);
      if (id !== renderId) return;
      const base = page.getViewport({ scale: 1 });
      const available = Math.max(150, canvases[i].parentElement.clientWidth);
      const displayScale = available / base.width * Number(zoom.value);
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      const scale = Math.min(displayScale * ratio, Math.sqrt(16000000 / (base.width * base.height)));
      const viewport = page.getViewport({ scale });
      const canvas = canvases[i];
      canvas.width = Math.ceil(viewport.width); canvas.height = Math.ceil(viewport.height);
      canvas.style.width = available * Number(zoom.value) + 'px'; canvas.style.height = 'auto';
      const task = page.render({ canvasContext: canvas.getContext('2d'), viewport });
      tasks.push(task); await task.promise;
    }
  } catch (error) {
    if (error.name !== 'RenderingCancelledException' && id === renderId) status.textContent = error.message;
  }
}
prev.addEventListener('click', () => { if (pageNumber > 1) { pageNumber--; renderPages(); } });
next.addEventListener('click', () => { if (documents[0] && pageNumber < documents[0].numPages) { pageNumber++; renderPages(); } });
zoom.addEventListener('change', renderPages);

form.addEventListener('submit', async event => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) return;
  clearComparison(); const current = revision;
  status.textContent = 'Preparing comparison…';
  try {
    const response = await fetch(form.dataset.api, { method: 'POST', body: new FormData(form) });
    if (!response.ok) throw new Error((await response.json()).message || 'Compression failed.');
    const blob = await response.blob();
    const applied = response.headers.get('X-Compression-Mode');
    const pdfjs = await import(form.dataset.pdfjs);
    pdfjs.GlobalWorkerOptions.workerSrc = form.dataset.worker;
    const loaded = await Promise.all([file, blob].map(async item =>
      pdfjs.getDocument({ data: await item.arrayBuffer() }).promise));
    if (current !== revision) { loaded.forEach(doc => doc.destroy?.()); return; }
    documents = loaded; resultBlob = blob; pageNumber = 1; zoom.value = '1';
    const saving = Math.max(0, (1 - blob.size / file.size) * 100);
    const description = { original: 'Original retained because no smaller result was found',
      lossless: 'Lossless optimization', balanced: 'Balanced image compression', small: 'Higher image compression' }[applied] || '';
    sizes.textContent = bytes(file.size) + ' → ' + bytes(blob.size) + ' · ' + saving.toFixed(1) + '% smaller. ' + description + '.';
    comparison.hidden = false; status.textContent = 'Compare pages before downloading.';
    await renderPages();
  } catch (error) { if (current === revision) status.textContent = error.message || 'Could not prepare comparison.'; }
});
downloadButton.addEventListener('click', () => {
  if (!resultBlob) return;
  const url = URL.createObjectURL(resultBlob), link = document.createElement('a');
  link.href = url; link.download = 'compressed.pdf'; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
});
