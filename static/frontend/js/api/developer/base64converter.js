(() => {

    const el = id => document.getElementById(id);

    const API = el("base64Tool").dataset.api;

    const MAX_FILE_SIZE = 2 * 1024 * 1024;

    const MAX_INPUT_SIZE = 3 * 1024 * 1024;

    let decodedBytes = null;


    function byteSize(text) {

        return new TextEncoder()
            .encode(text).length;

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


    function showMessage(message, success) {

        const box = el("base64Message");

        box.textContent = message;

        box.className = success

            ? "base64-success"

            : "base64-error";

        box.hidden = false;

    }


    function resetResult() {

        decodedBytes = null;

        el("base64Output").value = "";

        el("outputSize").textContent = "0 Bytes";

        el("base64Result").hidden = true;

        el("base64Message").hidden = true;

        el("downloadFileBtn").hidden = true;

    }


    // Convert binary bytes to Base64

    function bytesToBase64(bytes) {

        let binary = "";

        const chunkSize = 8192;

        for (
            let i = 0;
            i < bytes.length;
            i += chunkSize
        ) {

            binary += String.fromCharCode(

                ...bytes.subarray(
                    i,
                    i + chunkSize
                )

            );

        }

        return btoa(binary);

    }


    // Encode text or file bytes

    function encodeBytes(bytes) {

        if (bytes.length > MAX_FILE_SIZE) {

            throw new Error(
                "Maximum data size is 2 MB."
            );

        }

        let output = bytesToBase64(bytes);

        if (
            el("base64Variant").value === "urlsafe"
        ) {

            output = output
                .replace(/\+/g, "-")
                .replace(/\//g, "_");

        }

        if (!el("includePadding").checked) {

            output = output.replace(/=+$/, "");

        }

        return output;

    }


    // Decode Base64 into binary bytes

    function decodeBytes(
        text,
        variant = el("base64Variant").value
    ) {

        if (text.startsWith("data:")) {

            const index = text.indexOf(",");

            if (
                index === -1
                || !text.slice(0, index)
                    .toLowerCase()
                    .endsWith(";base64")
            ) {

                throw new Error(
                    "Invalid Base64 Data URL."
                );

            }

            text = text.slice(index + 1);

        }

        text = text.replace(/[ \t\r\n]/g, "");

        const pattern = variant === "urlsafe"

            ? /^[A-Za-z0-9_-]+={0,2}$/

            : /^[A-Za-z0-9+/]+={0,2}$/;

        if (!pattern.test(text)) {

            throw new Error(
                "Invalid Base64 characters."
            );

        }

        if (
            text.includes("=")
            && text.length % 4 !== 0
        ) {

            throw new Error(
                "Invalid Base64 padding."
            );

        }

        if (text.length % 4 === 1) {

            throw new Error(
                "Invalid Base64 length."
            );

        }

        if (variant === "urlsafe") {

            text = text
                .replace(/-/g, "+")
                .replace(/_/g, "/");

        }

        text = text.padEnd(

            Math.ceil(text.length / 4) * 4,

            "="

        );

        const binary = atob(text);

        const bytes = Uint8Array.from(

            binary,

            char => char.charCodeAt(0)

        );

        if (bytes.length > MAX_FILE_SIZE) {

            throw new Error(
                "Decoded data exceeds 2 MB."
            );

        }

        if (bytesToBase64(bytes) !== text) {

            throw new Error(
                "Invalid Base64 padding bits."
            );

        }

        return bytes;

    }


    // Browser-side processing

    function processBrowser(text, action) {

        let output = "";

        let binaryData = false;

        let outputSize = 0;

        if (action === "encode") {

            const bytes = new TextEncoder()
                .encode(text);

            output = encodeBytes(bytes);

            outputSize = byteSize(output);

        } else {

            decodedBytes = decodeBytes(text);

            outputSize = decodedBytes.length;

            try {

                output = new TextDecoder(

                    "utf-8",

                    {
                        fatal: true,
                        ignoreBOM: true
                    }

                ).decode(decodedBytes);

            } catch {

                binaryData = true;

            }

        }

        return {

            action: action,

            output: output,

            original_size: byteSize(text),

            output_size: outputSize,

            binary_data: binaryData

        };

    }


    // Python API processing

    async function processAPI(text, action) {

        const response = await fetch(API, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                text: text,

                action: action,

                variant: el("base64Variant").value,

                padding: el("includePadding").checked

            })

        });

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

                result.message || "Conversion failed"

            );

        }

        if (result.data.file_base64) {

            decodedBytes = decodeBytes(

                result.data.file_base64,

                "standard"

            );

        }

        return result.data;

    }


    function renderResult(result) {

        el("base64Output").value = result.output;

        el("outputSize").textContent =

            readableSize(result.output_size);

        el("originalBytes").textContent =

            readableSize(result.original_size);

        el("convertedBytes").textContent =

            readableSize(result.output_size);

        const change = result.original_size

            ? (
                (result.output_size - result.original_size)
                / result.original_size * 100
            )

            : 0;

        el("sizeChange").textContent =

            `${change.toFixed(2)}%`;

        el("operationType").textContent =

            result.action === "encode"

                ? "Encode"

                : "Decode";

        el("dataType").textContent =

            result.action === "encode"

                ? "Base64"

                : result.binary_data

                    ? "Binary"

                    : "UTF-8 Text";

        const maxSize = Math.max(

            result.original_size,

            result.output_size,

            1

        );

        el("originalBar").style.width =

            `${result.original_size / maxSize * 100}%`;

        el("convertedBar").style.width =

            `${result.output_size / maxSize * 100}%`;

        el("originalLabel").textContent =

            `Original: ${readableSize(result.original_size)}`;

        el("convertedLabel").textContent =

            `Converted: ${readableSize(result.output_size)}`;

        el("downloadFileBtn").hidden =

            decodedBytes === null;

        el("base64Result").hidden = false;

    }


    function setBusy(busy) {

        document.querySelectorAll(

            "#base64Tool button, #base64Tool select, #base64Tool input, #base64Tool textarea"

        ).forEach(control => {

            control.disabled = busy;

        });

    }


    async function run(action) {

        resetResult();

        const text = el("base64Input").value;

        if (!text.length) {

            showMessage(
                "Please enter input data.",
                false
            );

            return;

        }

        if (byteSize(text) > MAX_INPUT_SIZE) {

            showMessage(
                "Maximum input size is 3 MB.",
                false
            );

            return;

        }

        setBusy(true);

        try {

            const result =

                el("processingMode").value === "api"

                    ? await processAPI(text, action)

                    : processBrowser(text, action);

            renderResult(result);

            showMessage(

                result.binary_data

                    ? "Binary data decoded. Download the decoded file."

                    : "Conversion completed successfully.",

                true

            );

        } catch (error) {

            resetResult();

            showMessage(error.message, false);

        } finally {

            setBusy(false);

        }

    }


    el("encodeBtn").onclick = () => run("encode");

    el("decodeBtn").onclick = () => run("decode");


    el("processingMode").onchange = () => {

        el("privacyNotice").textContent =

            el("processingMode").value === "browser"

                ? "Data is processed locally in your browser."

                : "Text conversion sends data to the Flask server. File encoding remains local.";

    };


    el("base64Input").oninput = () => {

        resetResult();

        el("inputSize").textContent =

            readableSize(

                byteSize(el("base64Input").value)

            );

    };


    // Swap input and output

    el("swapBtn").onclick = () => {

        const output = el("base64Output").value;

        if (!output) return;

        el("base64Input").value = output;

        el("base64Input").oninput();

    };


    // Sample text

    el("sampleBtn").onclick = () => {

        el("base64Input").value =

            "Hello World! नमस्ते\nRR Web Development";

        el("base64Input").oninput();

    };


    // Clear data

    el("clearBtn").onclick = () => {

        el("base64Input").value = "";

        el("fileInput").value = "";

        el("inputSize").textContent = "0 Bytes";

        resetResult();

    };


    // File upload

    el("uploadBtn").onclick = () => {

        el("fileInput").click();

    };


    el("fileInput").onchange = async () => {

        const file = el("fileInput").files[0];

        if (!file) return;

        resetResult();

        if (
            file.size > MAX_FILE_SIZE
            || file.size === 0
        ) {

            showMessage(
                "Upload a non-empty file up to 2 MB.",
                false
            );

            el("fileInput").value = "";

            return;

        }

        setBusy(true);

        try {

            const buffer = await file.arrayBuffer();

            const bytes = new Uint8Array(buffer);

            let output = encodeBytes(bytes);

            if (el("includeDataUrl").checked) {

                // Data URLs use standard padded Base64

                const mime =

                    /^[\w.+-]+\/[\w.+-]+$/.test(file.type)

                        ? file.type

                        : "application/octet-stream";

                output =

                    `data:${mime};base64,` +

                    bytesToBase64(bytes);

                el("base64Variant").value = "standard";

                el("includePadding").checked = true;

            }

            el("base64Input").value = "";

            el("inputSize").textContent =

                readableSize(file.size);

            renderResult({

                action: "encode",

                output: output,

                original_size: file.size,

                output_size: byteSize(output),

                binary_data: false

            });

            showMessage(

                `File encoded successfully: ${file.name}`,

                true

            );

        } catch (error) {

            showMessage(error.message, false);

        } finally {

            el("fileInput").value = "";

            setBusy(false);

        }

    };


    // Copy output

    el("copyBtn").onclick = async () => {

        const output = el("base64Output").value;

        if (!output) return;

        try {

            await navigator.clipboard.writeText(output);

            showMessage(
                "Output copied successfully.",
                true
            );

        } catch {

            el("base64Output").select();

            showMessage(
                "Clipboard unavailable. Copy manually.",
                false
            );

        }

    };


    // Common download function

    function downloadFile(data, filename, mime) {

        const blob = new Blob(

            [data],

            { type: mime }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = filename;

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    }


    // Download output as text

    el("downloadBtn").onclick = () => {

        const output = el("base64Output").value;

        if (!output) return;

        downloadFile(

            output,

            "base64-output.txt",

            "text/plain;charset=utf-8"

        );

    };


    // Download original decoded bytes

    el("downloadFileBtn").onclick = () => {

        if (decodedBytes === null) return;

        downloadFile(

            decodedBytes,

            "decoded-file.bin",

            "application/octet-stream"

        );

    };

})();