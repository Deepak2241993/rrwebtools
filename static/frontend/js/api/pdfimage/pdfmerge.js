const el = id => document.getElementById(id);

const tool = el("pdfMergeTool");

const API_URL = tool.dataset.api;

const MAX_FILES = 20;

const MAX_FILE_SIZE = 25 * 1024 * 1024;

const MAX_TOTAL_SIZE = 100 * 1024 * 1024;

const MAX_TOTAL_PAGES = 500;

const MAX_OUTPUT_SIZE = 150 * 1024 * 1024;

let selectedFiles = [];

let mergedBlob = null;

let mergedFilename = "";

let busy = false;

let dragId = null;

let nextId = 1;

let pdfjsPromise = null;

// Load PDF.js

async function getPdfJs() {

    if (!pdfjsPromise) {

        pdfjsPromise = import(tool.dataset.pdfjs)

            .then(pdfjs => {

                pdfjs.GlobalWorkerOptions.workerSrc =
                    tool.dataset.worker;

                return pdfjs;

            })

            .catch(error => {

                pdfjsPromise = null;

                throw error;

            });

    }

    return pdfjsPromise;

}

// Readable File Size

function readableSize(bytes) {

    if (bytes < 1024) {

        return `${bytes} B`;

    }

    if (bytes < 1024 * 1024) {

        return `${(bytes / 1024).toFixed(2)} KB`;

    }

    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;

}

// Show Message

function showMessage(message, success = true) {

    const box = el("pdfMessage");

    box.textContent = message;

    box.className = success

        ? "pdf-success"

        : "pdf-error";

    box.hidden = false;

}

// Processing Mode

function updateMode() {

    const browserMode =
        el("processingMode").value === "browser";

    el("pdfPrivacyNotice").textContent = browserMode

        ? "Your PDF files are processed locally in your browser. Files are not uploaded to the server."

        : "Your PDF files are uploaded to the RRInfo server for merging.";

    resetResult();

}

el("processingMode").onchange = updateMode;

// Output Filename

function getOutputFilename() {

    let name = el("outputFilename").value.trim();

    name = name.replace(/\.pdf$/i, "");

    name = name.replace(/[^a-zA-Z0-9_-]/g, "_");

    name = name.substring(0, 100);

    return `${name || "merged"}.pdf`;

}

// Reset Result

function resetResult() {

    mergedBlob = null;

    mergedFilename = "";

    el("pdfMergeResult").hidden = true;

    el("pdfProgressSection").hidden = true;

}

el("outputFilename").oninput = resetResult;

// Busy State

function setBusy(status) {

    busy = status;

    tool.querySelectorAll(
        "button, input, select"
    ).forEach(control => {

        control.disabled = status;

    });

    el("pdfDropZone").classList.toggle(
        "pdf-busy",
        status
    );

    if (!status) {

        updateStatistics();

    }

}

// Update Progress

function updateProgress(percent, message) {

    percent = Math.max(
        0,
        Math.min(100, percent)
    );

    el("pdfProgressSection").hidden = false;

    el("pdfProgressBar").style.width =
        `${percent}%`;

    el("pdfProgressValue").textContent =
        `${Math.round(percent)}%`;

    el("pdfProgressText").textContent = message;

}

// Calculate Total File Size

function getTotalSize() {

    return selectedFiles.reduce(

        (total, item) => total + item.size,

        0

    );

}

// Calculate Total Pages

function getTotalPages() {

    return selectedFiles.reduce(

        (total, item) => total + item.pages,

        0

    );

}

// Update Statistics

function updateStatistics() {

    el("totalFiles").textContent =
        selectedFiles.length;

    el("totalPages").textContent =
        getTotalPages();

    el("totalSize").textContent =
        readableSize(getTotalSize());

    el("pdfFilesSection").hidden =
        selectedFiles.length === 0;

    el("mergePdfBtn").disabled =
        busy || selectedFiles.length < 2;

    el("addMoreBtn").disabled =
        busy || selectedFiles.length >= MAX_FILES;

}

// Generate PDF Thumbnail

async function getPdfDetails(file) {

    const pdfjs = await getPdfJs();

    const buffer = await file.arrayBuffer();

    const loadingTask = pdfjs.getDocument({

        data: new Uint8Array(buffer),

        isEvalSupported: false,

        enableXfa: false

    });

    let pdf = null;

    try {

        pdf = await loadingTask.promise;

        if (pdf.numPages < 1) {

            throw new Error("PDF contains no pages.");

        }

        if (pdf.numPages > MAX_TOTAL_PAGES) {

            throw new Error("PDF exceeds page limit.");

        }

        const page = await pdf.getPage(1);

        const originalViewport = page.getViewport({

            scale: 1

        });

        const scale = Math.min(

            180 / originalViewport.width,

            230 / originalViewport.height

        );

        const viewport = page.getViewport({

            scale: scale

        });

        const canvas = document.createElement("canvas");

        const context = canvas.getContext("2d");

        canvas.width = Math.max(
            1,
            Math.ceil(viewport.width)
        );

        canvas.height = Math.max(
            1,
            Math.ceil(viewport.height)
        );

        await page.render({

            canvasContext: context,

            viewport: viewport

        }).promise;

        const thumbnail = canvas.toDataURL(
            "image/png"
        );

        return {

            pages: pdf.numPages,

            thumbnail: thumbnail

        };

    } finally {

        await loadingTask.destroy();

    }

}

// Add PDF Files

async function addFiles(files) {

    if (busy || !files.length) return;

    resetResult();

    el("pdfMessage").hidden = true;

    setBusy(true);

    const errors = [];

    let added = 0;

    try {

        for (const file of files) {

            try {

                if (selectedFiles.length >= MAX_FILES) {

                    errors.push(
                        "Maximum 20 PDF files are allowed."
                    );

                    break;

                }

                if (!file.name.toLowerCase().endsWith(".pdf")) {

                    throw new Error("Invalid PDF extension.");

                }

                if (file.size === 0) {

                    throw new Error("File is empty.");

                }

                if (file.size > MAX_FILE_SIZE) {

                    throw new Error("File exceeds 25 MB.");

                }

                if (getTotalSize() + file.size > MAX_TOTAL_SIZE) {

                    throw new Error("Total size exceeds 100 MB.");

                }

                const signature = await file.slice(0, 5).text();

                if (signature !== "%PDF-") {

                    throw new Error("Invalid PDF signature.");

                }

                const details = await getPdfDetails(file);

                if (
                    getTotalPages() + details.pages
                    > MAX_TOTAL_PAGES
                ) {

                    throw new Error("Total pages exceed 500.");

                }

                selectedFiles.push({

                    id: nextId++,

                    file: file,

                    name: file.name,

                    size: file.size,

                    pages: details.pages,

                    thumbnail: details.thumbnail

                });

                added++;

            } catch (error) {

                const message =

                    error.name === "PasswordException"

                        ? "Password-protected PDF is not supported."

                        : error.message;

                errors.push(
                    `${file.name}: ${message}`
                );

            }

        }

        renderFiles();

        if (errors.length) {

            showMessage(

                `${added} file(s) added. ${errors.join(" | ")}`,

                false

            );

        } else {

            showMessage(
                `${added} PDF file(s) added successfully.`
            );

        }

    } finally {

        setBusy(false);

        el("pdfFileInput").value = "";

    }

}

// Create Action Button

function createButton(icon, title, callback) {

    const button = document.createElement("button");

    button.type = "button";

    button.className = "pdf-card-btn";

    button.title = title;

    button.setAttribute("aria-label", title);

    const iconElement = document.createElement("i");

    iconElement.className = `fa ${icon}`;

    button.appendChild(iconElement);

    button.onclick = callback;

    return button;

}

// Move File Up or Down

function moveFile(index, direction) {

    if (busy) return;

    const newIndex = index + direction;

    if (
        newIndex < 0
        || newIndex >= selectedFiles.length
    ) {

        return;

    }

    [

        selectedFiles[index],

        selectedFiles[newIndex]

    ] = [

        selectedFiles[newIndex],

        selectedFiles[index]

    ];

    resetResult();

    renderFiles();

}

// Remove PDF File

function removeFile(id) {

    if (busy) return;

    selectedFiles = selectedFiles.filter(

        item => item.id !== id

    );

    resetResult();

    renderFiles();

}

// Reorder PDF Files

function reorderFiles(sourceId, targetId) {

    if (busy || sourceId === targetId) return;

    const sourceIndex = selectedFiles.findIndex(

        item => item.id === sourceId

    );

    const targetIndex = selectedFiles.findIndex(

        item => item.id === targetId

    );

    if (sourceIndex < 0 || targetIndex < 0) return;

    const [moved] = selectedFiles.splice(

        sourceIndex,

        1

    );

    selectedFiles.splice(

        targetIndex,

        0,

        moved

    );

    resetResult();

    renderFiles();

}

// Render Selected PDF Cards

function renderFiles() {

    const container = el("pdfFileList");

    container.replaceChildren();

    selectedFiles.forEach((item, index) => {

        const card = document.createElement("div");

        card.className = "pdf-file-card";

        card.draggable = true;

        card.dataset.id = item.id;

        // Order Number

        const order = document.createElement("span");

        order.className = "pdf-file-order";

        order.textContent = index + 1;

        // Drag Icon

        const dragIcon = document.createElement("i");

        dragIcon.className =
            "fa fa-grip-vertical pdf-drag-icon";

        // Thumbnail

        const preview = document.createElement("div");

        preview.className = "pdf-thumbnail";

        const image = document.createElement("img");

        image.src = item.thumbnail;

        image.alt = `First page of ${item.name}`;

        image.draggable = false;

        preview.appendChild(image);

        // File Details

        const details = document.createElement("div");

        details.className = "pdf-file-details";

        const name = document.createElement("h4");

        name.textContent = item.name;

        name.title = item.name;

        const info = document.createElement("p");

        info.textContent =

            `${item.pages} pages • ${readableSize(item.size)}`;

        details.append(name, info);

        // File Actions

        const actions = document.createElement("div");

        actions.className = "pdf-file-actions";

        const up = createButton(

            "fa-arrow-up",

            "Move up",

            () => moveFile(index, -1)

        );

        const down = createButton(

            "fa-arrow-down",

            "Move down",

            () => moveFile(index, 1)

        );

        const remove = createButton(

            "fa-trash",

            "Remove PDF",

            () => removeFile(item.id)

        );

        remove.classList.add("pdf-remove-btn");

        actions.append(up, down, remove);

        // Drag and Drop Reordering

        card.addEventListener("dragstart", event => {

            if (busy) {

                event.preventDefault();

                return;

            }

            dragId = item.id;

            event.dataTransfer.effectAllowed = "move";

            event.dataTransfer.setData(

                "text/plain",

                String(item.id)

            );

            card.classList.add("pdf-dragging");

        });

        card.addEventListener("dragover", event => {

            if (busy || dragId === null) return;

            event.preventDefault();

            card.classList.add("pdf-drag-over");

        });

        card.addEventListener("dragleave", () => {

            card.classList.remove("pdf-drag-over");

        });

        card.addEventListener("drop", event => {

            event.preventDefault();

            card.classList.remove("pdf-drag-over");

            if (dragId !== null) {

                reorderFiles(dragId, item.id);

            }

            dragId = null;

        });

        card.addEventListener("dragend", () => {

            dragId = null;

            card.classList.remove("pdf-dragging");

            document.querySelectorAll(

                ".pdf-drag-over"

            ).forEach(element => {

                element.classList.remove("pdf-drag-over");

            });

        });

        card.append(

            order,

            dragIcon,

            preview,

            details,

            actions

        );

        container.appendChild(card);

    });

    updateStatistics();

}

// Select PDF Files

el("selectPdfBtn").onclick = () => {

    if (!busy) el("pdfFileInput").click();

};

el("addMoreBtn").onclick = () => {

    if (!busy) el("pdfFileInput").click();

};

el("pdfFileInput").onchange = event => {

    addFiles(Array.from(event.target.files));

};

// Drag and Drop Upload

const dropZone = el("pdfDropZone");

dropZone.addEventListener("dragover", event => {

    event.preventDefault();

    if (!busy) {

        dropZone.classList.add("pdf-drop-active");

    }

});

dropZone.addEventListener("dragleave", () => {

    dropZone.classList.remove("pdf-drop-active");

});

dropZone.addEventListener("drop", event => {

    event.preventDefault();

    dropZone.classList.remove("pdf-drop-active");

    if (!busy) {

        addFiles(

            Array.from(event.dataTransfer.files)

        );

    }

});

// Sort PDF Files by Name

el("sortFilesBtn").onclick = () => {

    if (busy) return;

    selectedFiles.sort(

        (a, b) => a.name.localeCompare(

            b.name,

            undefined,

            { numeric: true }

        )

    );

    resetResult();

    renderFiles();

};

// Clear All PDF Files

function clearFiles() {

    if (busy) return;

    selectedFiles = [];

    el("pdfFileInput").value = "";

    el("pdfMessage").hidden = true;

    resetResult();

    renderFiles();

}

el("clearFilesBtn").onclick = clearFiles;

// Browser Mode PDF Merge

async function mergeBrowser() {

    if (!window.PDFLib) {

        throw new Error("PDF library not loaded.");

    }

    const { PDFDocument } = window.PDFLib;

    const mergedPdf = await PDFDocument.create();

    for (let i = 0; i < selectedFiles.length; i++) {

        const item = selectedFiles[i];

        updateProgress(

            5 + (i / selectedFiles.length) * 85,

            `Merging ${item.name}...`

        );

        const buffer = await item.file.arrayBuffer();

        const pdf = await PDFDocument.load(buffer);

        const copiedPages = await mergedPdf.copyPages(

            pdf,

            pdf.getPageIndices()

        );

        copiedPages.forEach(page => {

            mergedPdf.addPage(page);

        });

        // Allow progress UI to refresh

        await new Promise(

            resolve => setTimeout(resolve, 0)

        );

    }

    updateProgress(

        95,

        "Generating merged PDF..."

    );

    const pdfBytes = await mergedPdf.save();

    if (pdfBytes.byteLength > MAX_OUTPUT_SIZE) {

        throw new Error(
            "Merged PDF exceeds output size limit."
        );

    }

    return {

        blob: new Blob(

            [pdfBytes],

            { type: "application/pdf" }

        ),

        pages: mergedPdf.getPageCount()

    };

}

// API Mode PDF Merge

function mergeAPI() {

    return new Promise((resolve, reject) => {

        const formData = new FormData();

        selectedFiles.forEach(item => {

            formData.append(

                "files",

                item.file,

                item.name

            );

        });

        formData.append(

            "filename",

            getOutputFilename()

        );

        const xhr = new XMLHttpRequest();

        xhr.open("POST", API_URL);

        xhr.responseType = "blob";

        xhr.timeout = 180000;

        // Upload Progress

        xhr.upload.onprogress = event => {

            if (event.lengthComputable) {

                updateProgress(

                    (event.loaded / event.total) * 70,

                    "Uploading PDF files..."

                );

            }

        };

        xhr.upload.onload = () => {

            updateProgress(

                70,

                "Server is merging PDF files..."

            );

        };

        // Download Progress

        xhr.onprogress = event => {

            if (event.lengthComputable) {

                updateProgress(

                    70 + (event.loaded / event.total) * 29,

                    "Receiving merged PDF..."

                );

            }

        };

        // API Response

        xhr.onload = async () => {

            try {

                const contentType =

                    xhr.getResponseHeader("Content-Type")

                    || "";

                if (

                    xhr.status >= 200

                    && xhr.status < 300

                    && contentType.includes("application/pdf")

                ) {

                    if (xhr.response.size > MAX_OUTPUT_SIZE) {

                        throw new Error(
                            "Merged PDF exceeds output size limit."
                        );

                    }

                    resolve({

                        blob: xhr.response,

                        pages: Number(

                            xhr.getResponseHeader("X-Total-Pages")

                            || getTotalPages()

                        )

                    });

                } else {

                    let message =
                        `Server error: HTTP ${xhr.status}`;

                    if (
                        contentType.includes("application/json")
                    ) {

                        const text = await xhr.response.text();

                        const data = JSON.parse(text);

                        message = data.message || message;

                    }

                    reject(new Error(message));

                }

            } catch (error) {

                reject(error);

            }

        };

        xhr.onerror = () => {

            reject(new Error("Network connection failed."));

        };

        xhr.ontimeout = () => {

            reject(new Error("PDF processing timed out."));

        };

        xhr.onabort = () => {

            reject(new Error("PDF processing cancelled."));

        };

        xhr.send(formData);

    });

}

// Render Merge Result

function renderResult(result) {

    mergedBlob = result.blob;

    mergedFilename = getOutputFilename();

    el("mergedFilename").textContent =
        mergedFilename;

    el("mergedFiles").textContent =
        selectedFiles.length;

    el("mergedPages").textContent =
        result.pages;

    el("mergedSize").textContent =
        readableSize(mergedBlob.size);

    el("pdfMergeResult").hidden = false;

    updateProgress(

        100,

        "PDF merging completed."

    );

    showMessage("PDF merged successfully.");

}

// Main Merge Function

async function mergeFiles() {

    if (busy) return;

    if (selectedFiles.length < 2) {

        showMessage(

            "Please select at least two PDF files.",

            false

        );

        return;

    }

    resetResult();

    el("pdfMessage").hidden = true;

    setBusy(true);

    updateProgress(0, "Preparing PDF files...");

    try {

        let result;

        if (el("processingMode").value === "browser") {

            result = await mergeBrowser();

        } else {

            result = await mergeAPI();

        }

        renderResult(result);

    } catch (error) {

        resetResult();

        showMessage(

            error.message || "Unable to merge PDF files.",

            false

        );

    } finally {

        setBusy(false);

    }

}

el("mergePdfBtn").onclick = mergeFiles;

// Download Merged PDF

el("downloadPdfBtn").onclick = () => {

    if (!mergedBlob) {

        showMessage(

            "No merged PDF available.",

            false

        );

        return;

    }

    const url = URL.createObjectURL(mergedBlob);

    const link = document.createElement("a");

    link.href = url;

    link.download = mergedFilename;

    document.body.appendChild(link);

    link.click();

    link.remove();

    setTimeout(

        () => URL.revokeObjectURL(url),

        30000

    );

};

// Merge Again

el("mergeAgainBtn").onclick = () => {

    clearFiles();

    dropZone.scrollIntoView({

        behavior: "smooth"

    });

};

// Initial Load

updateMode();

updateStatistics();