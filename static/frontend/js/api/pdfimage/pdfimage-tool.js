const form = document.getElementById('toolForm');
const status = document.getElementById('toolStatus');
const fileInput = document.getElementById('toolFile');
const tool = form.dataset.tool;

function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url; link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

if (!['pdfeditor', 'pdfcompress'].includes(tool)) form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) return;
  status.textContent = 'Processing…';
  let completionMessage = 'Done. Your download is ready.';
  try {
    if (tool === 'imagetopdf') {
      const { PDFDocument } = window.PDFLib;
      const pdf = await PDFDocument.create();
      for (const imageFile of fileInput.files) {
        const bytes = await imageFile.arrayBuffer();
        let image;
        if (/\.png$/i.test(imageFile.name) || imageFile.type === 'image/png') image = await pdf.embedPng(bytes);
        else if (/\.jpe?g$/i.test(imageFile.name) || imageFile.type === 'image/jpeg') image = await pdf.embedJpg(bytes);
        else {
          const bitmap = await createImageBitmap(imageFile);
          const canvas = document.createElement('canvas'); canvas.width = bitmap.width; canvas.height = bitmap.height;
          canvas.getContext('2d').drawImage(bitmap, 0, 0);
          image = await pdf.embedPng(await (await new Promise(resolve => canvas.toBlob(resolve, 'image/png'))).arrayBuffer());
        }
        const page = pdf.addPage([image.width, image.height]);
        page.drawImage(image, { x: 0, y: 0, width: image.width, height: image.height });
      }
      download(new Blob([await pdf.save()], { type: 'application/pdf' }), 'images.pdf');
    } else if (tool === 'pdftoimage') {
      const pdfjs = await import(form.dataset.pdfjs);
      pdfjs.GlobalWorkerOptions.workerSrc = form.dataset.worker;
      const pdf = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
      for (let number = 1; number <= pdf.numPages; number++) {
        const page = await pdf.getPage(number);
        const viewport = page.getViewport({ scale: 1.5 });
        const canvas = document.createElement('canvas'); canvas.width = viewport.width; canvas.height = viewport.height;
        await page.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        download(blob, `${file.name.replace(/\.pdf$/i, '')}-page-${number}.png`);
      }
    } else {
      const response = await fetch(form.dataset.api, { method: 'POST', body: new FormData(form) });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.message || 'Processing failed.');
      }
      if (tool === 'pdfmetadata') {
        const metadata = await response.json();
        const result = document.getElementById('toolResult');
        result.textContent = JSON.stringify(metadata, null, 2);
        result.hidden = false;
        completionMessage = 'Metadata loaded.';
      } else {
        const disposition = response.headers.get('Content-Disposition') || '';
        const filename = disposition.match(/filename="?([^";]+)"?/i)?.[1] || 'processed-file';
        if (tool === 'pdfcompress') {
        const before = Number(response.headers.get('X-Original-Size'));
        const after = Number(response.headers.get('X-Output-Size'));
        completionMessage = before > 0 && after < before
          ? `Compressed from ${formatBytes(before)} to ${formatBytes(after)}.`
          : 'This PDF is already optimized; no safe size reduction was found.';
        }
        download(await response.blob(), filename);
      }
    }
    status.textContent = completionMessage;
  } catch (error) {
    status.textContent = error.message || 'Could not process this file.';
  }
});

function formatBytes(bytes) {
  return bytes < 1024 * 1024
    ? `${(bytes / 1024).toFixed(1)} KB`
    : `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

fileInput.multiple = tool === 'imagetopdf';
fileInput.accept = tool.includes('image') && !['pdftoimage'].includes(tool) ? 'image/*' :
  (tool === 'wordtopdf' ? '.docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document' : '.pdf');

if (tool === 'pdfwatermark') {
  const typeSelect = document.getElementById('watermarkType');
  const textOptions = document.getElementById('textWatermarkOptions');
  const imageOptions = document.getElementById('imageWatermarkOptions');
  const textInput = document.getElementById('watermarkText');
  const imageInput = document.getElementById('watermarkImage');
  const opacityInput = document.getElementById('watermarkOpacity');
  const opacityOutput = document.getElementById('watermarkOpacityValue');
  const positionInput = document.getElementById('watermarkPosition');
  const colorInput = document.getElementById('watermarkColor');
  const fontInput = document.getElementById('watermarkFontSize');
  const scaleInput = document.getElementById('watermarkImageScale');
  const canvas = document.getElementById('watermarkPreview');
  const ctx = canvas.getContext('2d');
  let previewImage = null;

  function updateWatermarkType() {
    const isImage = typeSelect.value === 'image';
    textOptions.hidden = isImage;
    imageOptions.hidden = !isImage;
    textInput.required = !isImage;
    imageInput.required = isImage;
    drawPreview();
  }

  function drawPreview() {
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#eef0f3'; ctx.fillRect(0, 0, w, h);
    const page = { x: 45, y: 18, w: 150, h: 284 };
    ctx.fillStyle = '#fff'; ctx.shadowColor = 'rgba(0,0,0,.18)'; ctx.shadowBlur = 8;
    ctx.fillRect(page.x, page.y, page.w, page.h); ctx.shadowBlur = 0;
    ctx.strokeStyle = '#c9cdd3'; ctx.strokeRect(page.x, page.y, page.w, page.h);
    const position = positionInput.value;
    const opacity = Number(opacityInput.value) / 100;
    const xMap = { left: page.x + 10, center: page.x + page.w / 2, right: page.x + page.w - 10 };
    const yMap = { top: page.y + 24, middle: page.y + page.h / 2, bottom: page.y + page.h - 22 };
    const horizontal = position.split('-').at(-1);
    const vertical = position.split('-')[0];
    ctx.globalAlpha = opacity;
    if (typeSelect.value === 'image' && previewImage) {
      const maxW = page.w * Number(scaleInput.value) / 100;
      const ratio = Math.min(maxW / previewImage.width, page.h * .5 / previewImage.height, 1);
      const iw = previewImage.width * ratio, ih = previewImage.height * ratio;
      const x = horizontal === 'left' ? page.x + 10 : horizontal === 'right' ? page.x + page.w - iw - 10 : page.x + (page.w - iw) / 2;
      const y = vertical === 'top' ? page.y + 12 : vertical === 'bottom' ? page.y + page.h - ih - 12 : page.y + (page.h - ih) / 2;
      ctx.drawImage(previewImage, x, y, iw, ih);
    } else if (typeSelect.value === 'text') {
      const text = textInput.value || 'CONFIDENTIAL';
      ctx.fillStyle = colorInput.value;
      ctx.font = `bold ${Math.max(8, Math.min(20, Number(fontInput.value) * .42))}px Arial`;
      ctx.textAlign = horizontal;
      ctx.textBaseline = vertical === 'top' ? 'top' : vertical === 'bottom' ? 'bottom' : 'middle';
      ctx.save();
      if (position === 'center') {
        ctx.translate(page.x + page.w / 2, page.y + page.h / 2);
        ctx.rotate(-Math.PI / 4);
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(text, 0, 0, page.w * 1.5);
      } else {
        ctx.fillText(text, xMap[horizontal], yMap[vertical], page.w - 20);
      }
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  }

  typeSelect.addEventListener('change', updateWatermarkType);
  imageInput.addEventListener('change', () => {
    const file = imageInput.files[0];
    previewImage = file ? new Image() : null;
    if (previewImage) {
      previewImage.onload = drawPreview;
      previewImage.src = URL.createObjectURL(file);
    } else drawPreview();
  });
  [textInput, opacityInput, positionInput, colorInput, fontInput, scaleInput]
    .forEach(control => control.addEventListener('input', () => {
      opacityOutput.value = `${opacityInput.value}%`;
      drawPreview();
    }));
  updateWatermarkType();
}
