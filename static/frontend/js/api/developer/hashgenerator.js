(() => {

    const el = id => document.getElementById(id);

    const tool = el("hashTool");

    const TEXT_API = tool.dataset.textApi;

    const FILE_API = tool.dataset.fileApi;

    const CHECK_API = tool.dataset.checkApi;

    const MAX_TEXT_SIZE = 2 * 1024 * 1024;

    const MAX_FILE_SIZE = 20 * 1024 * 1024;


    const BROWSER_ALGORITHMS = {

        sha1: "SHA-1",

        sha256: "SHA-256",

        sha384: "SHA-384",

        sha512: "SHA-512"

    };


    let generatedHashes = [];

    let selectedFile = null;


    function byteSize(text) {

        return new TextEncoder().encode(text).length;

    }


    function readableSize(bytes) {

        if (bytes < 1024) {

            return `${bytes} B`;

        }

        if (bytes < 1024 * 1024) {

            return `${(bytes / 1024).toFixed(2)} KB`;

        }

        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;

    }


    function showMessage(message, success = true) {

        const box = el("hashMessage");

        box.textContent = message;

        box.className = success

            ? "hash-success"

            : "hash-error";

        box.hidden = false;

    }


    function resetResult() {

        generatedHashes = [];

        el("hashResults").replaceChildren();

        el("hashStats").hidden = true;

        el("hashMessage").hidden = true;

        el("verificationResult").hidden = true;

    }


    function setBusy(busy) {

        tool.querySelectorAll(

            "button, input, select, textarea"

        ).forEach(control => {

            control.disabled = busy;

        });

    }


    // Tab Navigation

    const tabButtons = tool.querySelectorAll(
        ".hash-tab-btn"
    );

    const tabContents = tool.querySelectorAll(
        ".hash-tab-content"
    );


    function openTab(tabId) {

        tabButtons.forEach(button => {

            button.classList.toggle(

                "active",

                button.dataset.tab === tabId

            );

        });

        tabContents.forEach(content => {

            content.hidden = content.id !== tabId;

        });

        resetResult();

        if (
            tabId === "hashCheckerTab"
            && el("hashAlgorithm").value === "all"
        ) {

            el("hashAlgorithm").value = "sha256";

        }

    }


    tabButtons.forEach(button => {

        button.onclick = () => {

            openTab(button.dataset.tab);

        };

    });


    // Processing Mode

    function updateMode() {

        const browserMode =

            el("processingMode").value === "browser";

        const algorithm = el("hashAlgorithm");

        Array.from(algorithm.options).forEach(option => {

            option.disabled =

                browserMode

                && option.value !== "all"

                && !Object.hasOwn(

                    BROWSER_ALGORITHMS,

                    option.value

                );

        });

        if (algorithm.selectedOptions[0].disabled) {

            algorithm.value = "sha256";

        }

        el("privacyNotice").textContent = browserMode

            ? "Private mode: data stays in your browser. SHA-1, SHA-256, SHA-384 and SHA-512 are supported."

            : "API mode: text or files are sent to the server. All 10 algorithms are supported. Avoid confidential data.";

        resetResult();

    }


    el("processingMode").onchange = updateMode;


    // Browser Hash Generation

    async function browserHashes(
        bytes,
        algorithm = "all"
    ) {

        if (!window.crypto?.subtle) {

            throw new Error(

                "Browser hashing requires HTTPS or localhost."

            );

        }

        const selected = algorithm === "all"

            ? Object.keys(BROWSER_ALGORITHMS)

            : [algorithm];

        const results = [];

        for (const name of selected) {

            if (!Object.hasOwn(
                BROWSER_ALGORITHMS,
                name
            )) {

                throw new Error(
                    "This algorithm requires API mode."
                );

            }

            const buffer = await crypto.subtle.digest(

                BROWSER_ALGORITHMS[name],

                bytes

            );

            const digest = Array.from(

                new Uint8Array(buffer),

                byte => byte.toString(16).padStart(2, "0")

            ).join("");

            results.push({

                algorithm: name,

                name: BROWSER_ALGORITHMS[name],

                hash: digest,

                length: digest.length,

                bits: buffer.byteLength * 8

            });

        }

        return results;

    }


    // Common API Request

    async function requestAPI(url, data, isFile = false) {

        const options = {

            method: "POST",

            body: isFile

                ? data

                : JSON.stringify(data)

        };

        if (!isFile) {

            options.headers = {

                "Content-Type": "application/json"

            };

        }

        const response = await fetch(url, options);

        const contentType =

            response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {

            throw new Error(

                `Server error: HTTP ${response.status}`

            );

        }

        const result = await response.json();

        if (!response.ok || !result.status) {

            throw new Error(

                result.message || "Hash generation failed"

            );

        }

        return result.data;

    }


    // Format Hash Output

    function formatHash(hash) {

        return el("uppercaseHash").checked

            ? hash.toUpperCase()

            : hash.toLowerCase();

    }


    // Render Hash Results

    function renderHashes() {

        const container = el("hashResults");

        container.replaceChildren();

        generatedHashes.forEach(item => {

            const card = document.createElement("div");

            card.className = "hash-result-card";

            const header = document.createElement("div");

            header.className = "hash-result-header";

            const title = document.createElement("h3");

            title.textContent = item.name;

            const info = document.createElement("span");

            info.textContent =

                `${item.bits} bits | ${item.length} characters`;

            const copyBtn = document.createElement("button");

            copyBtn.type = "button";

            copyBtn.className = "hash-secondary-btn";

            copyBtn.textContent = "Copy";

            copyBtn.onclick = () => {

                copyText(formatHash(item.hash));

            };

            header.append(title, info, copyBtn);

            const output = document.createElement("div");

            output.className = "hash-output";

            output.textContent = formatHash(item.hash);

            card.append(header, output);

            if (
                item.algorithm === "md5"
                || item.algorithm === "sha1"
            ) {

                const warning = document.createElement("p");

                warning.className = "hash-legacy-warning";

                warning.textContent =

                    "Legacy algorithm — not recommended for security-sensitive use.";

                card.appendChild(warning);

            }

            container.appendChild(card);

        });

    }


    function renderStats(size, startTime) {

        el("inputSize").textContent =

            readableSize(size);

        el("hashCount").textContent =

            generatedHashes.length;

        el("processingTime").textContent =

            `${(performance.now() - startTime).toFixed(2)} ms`;

        el("hashStats").hidden = false;

    }


    // Text Hash Generator

    el("generateBtn").onclick = async () => {

        resetResult();

        const text = el("hashInput").value;

        const algorithm = el("hashAlgorithm").value;

        if (byteSize(text) > MAX_TEXT_SIZE) {

            showMessage(
                "Maximum text size is 2 MB.",
                false
            );

            return;

        }

        const startTime = performance.now();

        setBusy(true);

        try {

            if (el("processingMode").value === "browser") {

                const bytes = new TextEncoder().encode(text);

                generatedHashes = await browserHashes(

                    bytes,

                    algorithm

                );

            } else {

                const result = await requestAPI(

                    TEXT_API,

                    {

                        text,

                        algorithm

                    }

                );

                generatedHashes = result.hashes;

            }

            renderHashes();

            renderStats(byteSize(text), startTime);

            showMessage(
                "Hash generated successfully."
            );

        } catch (error) {

            showMessage(error.message, false);

        } finally {

            setBusy(false);

        }

    };


    // File Selection

    el("selectFileBtn").onclick = () => {

        el("hashFile").click();

    };


    el("hashFile").onchange = () => {

        resetResult();

        selectedFile = el("hashFile").files[0] || null;

        if (!selectedFile) {

            el("fileInfo").textContent =

                "No file selected";

            return;

        }

        if (selectedFile.size > MAX_FILE_SIZE) {

            showMessage(
                "Maximum file size is 20 MB.",
                false
            );

            selectedFile = null;

            el("hashFile").value = "";

            el("fileInfo").textContent =

                "No file selected";

            return;

        }

        el("fileInfo").textContent =

            `${selectedFile.name} | ${readableSize(selectedFile.size)}`;

    };


    // File Hash Generator

    el("generateFileBtn").onclick = async () => {

        resetResult();

        if (!selectedFile) {

            showMessage(
                "Please select a file.",
                false
            );

            return;

        }

        const algorithm = el("hashAlgorithm").value;

        const startTime = performance.now();

        setBusy(true);

        try {

            if (el("processingMode").value === "browser") {

                const buffer = await selectedFile.arrayBuffer();

                generatedHashes = await browserHashes(

                    buffer,

                    algorithm

                );

            } else {

                const formData = new FormData();

                formData.append("file", selectedFile);

                formData.append("algorithm", algorithm);

                const result = await requestAPI(

                    FILE_API,

                    formData,

                    true

                );

                generatedHashes = result.hashes;

            }

            renderHashes();

            renderStats(

                selectedFile.size,

                startTime

            );

            showMessage(
                "File hash generated successfully."
            );

        } catch (error) {

            showMessage(error.message, false);

        } finally {

            setBusy(false);

        }

    };


    // Hash Verification

    el("verifyBtn").onclick = async () => {

        resetResult();

        const text = el("verifyText").value;

        const expected = el("expectedHash")

            .value.trim().toLowerCase();

        const algorithm = el("hashAlgorithm").value;

        if (algorithm === "all") {

            showMessage(

                "Please select a single algorithm.",

                false

            );

            return;

        }

        if (!/^[a-f0-9]+$/.test(expected)) {

            showMessage(

                "Enter a valid hexadecimal hash.",

                false

            );

            return;

        }

        if (byteSize(text) > MAX_TEXT_SIZE) {

            showMessage(
                "Maximum text size is 2 MB.",
                false
            );

            return;

        }

        const startTime = performance.now();

        setBusy(true);

        try {

            let matched;

            let generatedHash;

            if (el("processingMode").value === "browser") {

                const results = await browserHashes(

                    new TextEncoder().encode(text),

                    algorithm

                );

                generatedHash = results[0].hash;

                if (expected.length !== generatedHash.length) {

                    throw new Error(

                        `Expected hash must contain ${generatedHash.length} characters.`

                    );

                }

                matched = generatedHash === expected;

            } else {

                const result = await requestAPI(

                    CHECK_API,

                    {

                        text,

                        hash: expected,

                        algorithm

                    }

                );

                matched = result.matched;

                generatedHash = result.generated_hash;

            }

            const box = el("verificationResult");

            box.className = matched

                ? "hash-success"

                : "hash-error";

            box.textContent = matched

                ? "✓ Hash matched successfully."

                : "✗ Hash does not match.";

            box.hidden = false;

            generatedHashes = [{

                algorithm,

                name: "Generated Hash",

                hash: generatedHash,

                length: generatedHash.length,

                bits: generatedHash.length * 4

            }];

            renderHashes();

            renderStats(byteSize(text), startTime);

        } catch (error) {

            showMessage(error.message, false);

        } finally {

            setBusy(false);

        }

    };


    // Copy Hash

    async function copyText(text) {

        try {

            await navigator.clipboard.writeText(text);

            showMessage("Hash copied successfully.");

        } catch {

            showMessage(
                "Clipboard unavailable. Copy manually.",
                false
            );

        }

    }


    // Copy All Hashes

    function getReport() {

        return generatedHashes.map(item =>

            `${item.name}: ${formatHash(item.hash)}`

        ).join("\n\n");

    }


    el("copyAllBtn").onclick = () => {

        if (!generatedHashes.length) {

            showMessage(
                "Generate hashes first.",
                false
            );

            return;

        }

        copyText(getReport());

    };


    // Download Hash Report

    el("downloadBtn").onclick = () => {

        if (!generatedHashes.length) {

            showMessage(
                "Generate hashes first.",
                false
            );

            return;

        }

        const blob = new Blob(

            [getReport()],

            { type: "text/plain;charset=utf-8" }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = "hash-report.txt";

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };


    // Uppercase / Lowercase

    el("uppercaseHash").onchange = renderHashes;


    // Reset stale results when inputs change

    [

        "hashInput",

        "verifyText",

        "expectedHash"

    ].forEach(id => {

        el(id).addEventListener("input", resetResult);

    });


    el("hashAlgorithm").onchange = resetResult;


    // Sample Text

    el("sampleBtn").onclick = () => {

        el("hashInput").value = "Hello World";

        resetResult();

    };


    // Clear Text

    el("clearBtn").onclick = () => {

        el("hashInput").value = "";

        resetResult();

    };


    updateMode();

    openTab("textHashTab");

})();