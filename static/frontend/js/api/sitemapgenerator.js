const el = id => document.getElementById(id);

const API = el("sitemapTool").dataset.api;

let scanId = sessionStorage.getItem("sitemap_scan_id");

let offset = 0;

let results = [];

let timer = null;

let busy = false;


async function apiRequest(url, method = "GET", body = null) {

    const options = { method };

    if (body !== null) {

        options.headers = {
            "Content-Type": "application/json"
        };

        options.body = JSON.stringify(body);

    }

    const response = await fetch(url, options);

    const contentType =
        response.headers.get("content-type") || "";

    if (!contentType.includes("application/json")) {

        console.error(
            "Server response:",
            await response.text()
        );

        throw new Error(
            `Server error: HTTP ${response.status}`
        );

    }

    const result = await response.json();

    if (!response.ok || !result.status) {

        throw new Error(
            result.message || "Request failed"
        );

    }

    return result.data;

}


function showError(message) {

    el("errorMessage").textContent = message;

}


function setRunning(running) {

    el("allBtn").disabled = running;

    el("nextBtn").disabled = running;

    el("stopBtn").disabled = !running;

    el("newBtn").disabled = running;

}


async function startScan(mode) {

    if (busy) return;

    busy = true;

    showError("");

    setRunning(true);

    try {

        if (scanId) {

            await apiRequest(
                `${API}/${scanId}/resume`,
                "POST",
                { mode }
            );

        } else {

            const url = el("websiteUrl").value.trim();

            if (!url) {

                throw new Error("Enter website URL");

            }

            const data = await apiRequest(
                API,
                "POST",
                {
                    url,
                    mode,
                    max_pages: Number(el("maxPages").value),
                    max_depth: Number(el("maxDepth").value)
                }
            );

            scanId = data.scan_id;

            sessionStorage.setItem(
                "sitemap_scan_id", scanId
            );

            offset = 0;

            results = [];

        }

        clearTimeout(timer);

        timer = setTimeout(pollStatus, 500);

    } catch (error) {

        showError(error.message);

        setRunning(false);

    } finally {

        busy = false;

    }

}


async function pollStatus() {

    if (!scanId) return;

    const currentScan = scanId;

    try {

        const data = await apiRequest(
            `${API}/${currentScan}`
        );

        if (scanId !== currentScan) return;

        el("websiteUrl").value = data.website;

        el("maxPages").value = data.max_pages;

        el("maxDepth").value = data.max_depth;

        ["discovered", "checked", "included",
         "skipped", "failed", "remaining"]
            .forEach(id => {

                el(id).textContent = data[id] || 0;

            });

        el("progressBar").style.width =
            `${data.progress}%`;

        el("scanStatus").textContent =
            `Status: ${data.status} | ` +
            `${data.checked} / ${data.target} pages`;

        el("currentUrl").textContent =
            data.current_url || "";

        if (data.error) {

            showError(data.error);

        }

        // Retrieve newly generated results in batches

        while (offset < data.checked) {

            const batch = await apiRequest(
                `${API}/${currentScan}/results?offset=${offset}`
            );

            if (scanId !== currentScan) return;

            if (!batch.results.length) break;

            results.push(...batch.results);

            offset = batch.next_offset;

        }

        renderTable();

        const running = [
            "queued", "running", "stopping"
        ].includes(data.status);

        setRunning(running);

        const hasResults = data.included > 0;

        el("xmlBtn").disabled = !hasResults;

        el("indexBtn").disabled = !hasResults;

        el("previewBtn").disabled = !hasResults;

        if (running) {

            timer = setTimeout(pollStatus, 1500);

        } else {

            const finished = [
                "completed", "limit_reached"
            ].includes(data.status);

            el("allBtn").disabled = finished;

            el("nextBtn").disabled = finished;

        }

    } catch (error) {

        showError(error.message);

        setRunning(false);

        // Retry temporary server errors.
        // New Scan can be used if the scan has expired.

        if (scanId === currentScan) {

            timer = setTimeout(pollStatus, 5000);

        }

    }

}


function renderTable() {

    const table = el("resultTable");

    const status = el("statusFilter").value;

    const search = el("searchUrl").value.toLowerCase();

    table.replaceChildren();

    const filtered = results.filter(item => {

        const matchStatus =
            !status || item.status === status;

        const matchSearch = (
            item.url + " " + item.reason
        ).toLowerCase().includes(search);

        return matchStatus && matchSearch;

    });

    const fragment = document.createDocumentFragment();

    filtered.forEach((item, index) => {

        const row = document.createElement("tr");

        const values = [
            index + 1,
            item.url,
            item.depth,
            item.http_status || "-",
            item.status,
            item.reason
        ];

        values.forEach((value, column) => {

            const cell = document.createElement("td");

            cell.textContent = value;

            if (column === 4) {

                cell.className =
                    `status-${item.status.toLowerCase()}`;

            }

            row.appendChild(cell);

        });

        fragment.appendChild(row);

    });

    table.appendChild(fragment);

}


el("allBtn").onclick = () => startScan("all");

el("nextBtn").onclick = () => startScan("next");


el("stopBtn").onclick = async () => {

    if (!scanId) return;

    try {

        await apiRequest(
            `${API}/${scanId}/stop`,
            "POST"
        );

        el("stopBtn").disabled = true;

    } catch (error) {

        showError(error.message);

    }

};


el("newBtn").onclick = () => {

    clearTimeout(timer);

    sessionStorage.removeItem("sitemap_scan_id");

    scanId = null;

    offset = 0;

    results = [];

    renderTable();

    ["discovered", "checked", "included",
     "skipped", "failed", "remaining"]
        .forEach(id => el(id).textContent = "0");

    el("progressBar").style.width = "0%";

    el("scanStatus").textContent = "Ready to scan";

    el("currentUrl").textContent = "";

    el("xmlPreview").value = "";

    el("xmlPreview").hidden = true;

    ["xmlBtn", "indexBtn", "previewBtn", "copyBtn"]
        .forEach(id => el(id).disabled = true);

    showError("");

    setRunning(false);

};


el("xmlBtn").onclick = () => {

    if (scanId) {

        window.location.href = `${API}/${scanId}/xml`;

    }

};


el("indexBtn").onclick = () => {

    if (scanId) {

        window.location.href = `${API}/${scanId}/index`;

    }

};


el("previewBtn").onclick = async () => {

    try {

        const response = await fetch(
            `${API}/${scanId}/xml`
        );

        if (!response.ok) {

            throw new Error("Unable to load XML");

        }

        el("xmlPreview").value = await response.text();

        el("xmlPreview").hidden = false;

        el("copyBtn").disabled = false;

    } catch (error) {

        showError(error.message);

    }

};


el("copyBtn").onclick = async () => {

    try {

        await navigator.clipboard.writeText(
            el("xmlPreview").value
        );

        el("copyBtn").textContent = "Copied!";

        setTimeout(() => {

            el("copyBtn").textContent = "Copy XML";

        }, 2000);

    } catch (error) {

        showError("Unable to copy XML");

    }

};


el("statusFilter").onchange = renderTable;

el("searchUrl").oninput = renderTable;


// Restore scan after page refresh

if (scanId) {

    pollStatus();

}