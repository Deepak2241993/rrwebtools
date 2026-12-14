(() => {

    const el = id => document.getElementById(id);

    const tool = el("apiTool");

    const API_URL = tool.dataset.api;

    const MAX_REQUEST_SIZE = 1024 * 1024;

    const MAX_RESPONSE_SIZE = 2 * 1024 * 1024;

    const REQUEST_TIMEOUT = 20000;

    let lastResponse = null;

    let busy = false;

    // Common Functions

    function value(id) {

        return el(id).value;

    }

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

        const box = el("apiMessage");

        box.textContent = message;

        box.className = success

            ? "api-success"

            : "api-error";

        box.hidden = false;

    }

    function setBusy(status) {

        busy = status;

        tool.querySelectorAll(
            "button, input, textarea, select"
        ).forEach(control => {

            control.disabled = status;

        });

        el("sendRequestBtn").textContent = status

            ? "Sending..."

            : "Send";

    }

    // Request Tabs

    tool.querySelectorAll(".api-tab-btn").forEach(button => {

        button.onclick = () => {

            tool.querySelectorAll(".api-tab-btn")
                .forEach(item => {

                    item.classList.toggle(
                        "active",
                        item === button
                    );

                });

            tool.querySelectorAll(".api-tab-content")
                .forEach(panel => {

                    panel.hidden =
                        panel.id !== button.dataset.tab;

                });

        };

    });

    // Response Tabs

    tool.querySelectorAll(".api-response-tab")
        .forEach(button => {

            button.onclick = () => {

                tool.querySelectorAll(".api-response-tab")
                    .forEach(item => {

                        item.classList.toggle(
                            "active",
                            item === button
                        );

                    });

                tool.querySelectorAll(".api-response-content")
                    .forEach(panel => {

                        panel.hidden =
                            panel.id !== button.dataset.response;

                    });

            };

        });

    // Dynamic Key / Value Rows

    function addRow(containerId, key = "", val = "") {

        const container = el(containerId);

        const row = document.createElement("div");

        row.className = "api-key-row";

        const keyInput = document.createElement("input");

        keyInput.type = "text";

        keyInput.className = "api-key";

        keyInput.placeholder = "Key";

        keyInput.value = key;

        const valueInput = document.createElement("input");

        valueInput.type = "text";

        valueInput.className = "api-value";

        valueInput.placeholder = "Value";

        valueInput.value = val;

        const removeBtn = document.createElement("button");

        removeBtn.type = "button";

        removeBtn.className = "api-remove-btn";

        removeBtn.textContent = "Remove";

        removeBtn.onclick = () => row.remove();

        row.append(
            keyInput,
            valueInput,
            removeBtn
        );

        container.appendChild(row);

    }

    function getRows(containerId) {

        const rows = [];

        el(containerId)
            .querySelectorAll(".api-key-row")
            .forEach(row => {

                const key = row.querySelector(
                    ".api-key"
                ).value.trim();

                const val = row.querySelector(
                    ".api-value"
                ).value;

                if (key) {

                    rows.push([key, val]);

                }

            });

        return rows;

    }

    el("addParamBtn").onclick = () => {

        addRow("paramsContainer");

    };

    el("addHeaderBtn").onclick = () => {

        addRow("headersContainer");

    };

    el("addFormBtn").onclick = () => {

        addRow("formContainer");

    };

    // Authorization Type

    function updateAuth() {

        const type = value("authType");

        el("bearerAuth").hidden = type !== "bearer";

        el("basicAuth").hidden = type !== "basic";

        el("apikeyAuth").hidden = type !== "apikey";

    }

    el("authType").onchange = updateAuth;

    // Request Body Type

    function updateBodyType() {

        const type = value("bodyType");

        el("rawBodyGroup").hidden =

            !["json", "text", "xml"].includes(type);

        el("formBodyGroup").hidden = type !== "form";

        el("formatJsonBtn").hidden = type !== "json";

    }

    el("bodyType").onchange = updateBodyType;

    // Processing Mode

    function updateMode() {

        el("apiPrivacy").textContent =

            value("processingMode") === "browser"

            ? "Requests go directly from your browser to the target API. CORS restrictions may apply."

            : "Requests are sent through the RRInfo server. Private IPs and non-standard ports are blocked. Avoid sensitive credentials.";

    }

    el("processingMode").onchange = updateMode;

    // Validate and Prepare URL

    function getRequestUrl() {

        let url;

        try {

            url = new URL(value("requestUrl").trim());

        } catch {

            throw new Error("Enter a valid API URL.");

        }

        if (!["http:", "https:"].includes(url.protocol)) {

            throw new Error(
                "Only HTTP and HTTPS URLs are allowed."
            );

        }

        if (url.username || url.password) {

            throw new Error(
                "URL credentials are not allowed."
            );

        }

        url.hash = "";

        getRows("paramsContainer")
            .forEach(([key, val]) => {

                url.searchParams.append(key, val);

            });

        if (url.href.length > 8192) {

            throw new Error("API URL is too long.");

        }

        return url.href;

    }

    // UTF-8 Base64 for Basic Authentication

    function encodeBase64(text) {

        const bytes = new TextEncoder().encode(text);

        let binary = "";

        for (const byte of bytes) {

            binary += String.fromCharCode(byte);

        }

        return btoa(binary);

    }

    // Prepare Headers

    function getRequestHeaders() {

        const headers = new Headers();

        getRows("headersContainer")
            .forEach(([key, val]) => {

                if (headers.has(key)) {

                    throw new Error(
                        `Duplicate header: ${key}`
                    );

                }

                headers.set(key, val);

            });

        const authType = value("authType");

        if (authType === "bearer") {

            const token = value("bearerToken").trim();

            if (!token) {

                throw new Error("Enter Bearer token.");

            }

            headers.set(
                "Authorization",
                `Bearer ${token}`
            );

        }

        if (authType === "basic") {

            const username = value("authUsername");

            const password = value("authPassword");

            if (!username || username.includes(":")) {

                throw new Error(
                    "Enter a valid Basic Auth username."
                );

            }

            const token = encodeBase64(
                `${username}:${password}`
            );

            headers.set(
                "Authorization",
                `Basic ${token}`
            );

        }

        if (authType === "apikey") {

            const key = value("apiKeyName").trim();

            const val = value("apiKeyValue");

            if (!key || !val) {

                throw new Error("Enter API key details.");

            }

            headers.set(key, val);

        }

        return headers;

    }

    // Prepare Request Body

    function getRequestBody(method, headers) {

        const type = value("bodyType");

        if (type === "none") {

            return null;

        }

        if (["GET", "HEAD"].includes(method)) {

            throw new Error(
                `${method} requests cannot contain a body. Select None.`
            );

        }

        let body = value("requestBody");

        switch (type) {

            case "json":

                try {

                    JSON.parse(body);

                } catch {

                    throw new Error("Invalid JSON body.");

                }

                headers.set(
                    "Content-Type",
                    "application/json"
                );

                break;

            case "text":

                headers.set(
                    "Content-Type",
                    "text/plain;charset=UTF-8"
                );

                break;

            case "xml":

                headers.set(
                    "Content-Type",
                    "application/xml;charset=UTF-8"
                );

                break;

            case "form":

                body = new URLSearchParams(
                    getRows("formContainer")
                ).toString();

                headers.set(
                    "Content-Type",
                    "application/x-www-form-urlencoded"
                );

                break;

        }

        if (byteSize(body) > MAX_REQUEST_SIZE) {

            throw new Error(
                "Maximum request body size is 1 MB."
            );

        }

        return body;

    }

    // Prepare Complete Request

    function prepareRequest() {

        const method = value("requestMethod");

        const headers = getRequestHeaders();

        const body = getRequestBody(method, headers);

        const url = getRequestUrl();

        if (
            url.startsWith("http:")
            && (
                value("authType") !== "none"
                || headers.has("authorization")
                || headers.has("x-api-key")
            )
        ) {

            throw new Error(
                "Use HTTPS when sending authentication credentials."
            );

        }

        return {

            url,

            method,

            headers: Object.fromEntries(
                headers.entries()
            ),

            body

        };

    }

    // Format JSON

    el("formatJsonBtn").onclick = () => {

        try {

            const parsed = JSON.parse(
                value("requestBody")
            );

            el("requestBody").value = JSON.stringify(
                parsed,
                null,
                4
            );

            showMessage("JSON formatted successfully.");

        } catch {

            showMessage("Invalid JSON body.", false);

        }

    };

    // Read Browser Response with Size Limit

    async function readLimitedResponse(response) {

        if (!response.body) {

            return {

                text: "",

                size: 0,

                truncated: false,

                binary: false

            };

        }

        const reader = response.body.getReader();

        const chunks = [];

        let size = 0;

        let truncated = false;

        try {

            while (true) {

                const { done, value } = await reader.read();

                if (done) break;

                const remaining = MAX_RESPONSE_SIZE - size;

                if (value.length > remaining) {

                    chunks.push(
                        value.slice(0, remaining)
                    );

                    size += remaining;

                    truncated = true;

                    await reader.cancel();

                    break;

                }

                chunks.push(value);

                size += value.length;

            }

        } finally {

            reader.releaseLock();

        }

        const bytes = new Uint8Array(size);

        let offset = 0;

        for (const chunk of chunks) {

            bytes.set(chunk, offset);

            offset += chunk.length;

        }

        try {

            const text = new TextDecoder(
                "utf-8",
                { fatal: !truncated }
            ).decode(bytes);

            return {

                text,

                size,

                truncated,

                binary: false

            };

        } catch {

            return {

                text: "Binary or non-UTF-8 response preview is not supported.",

                size,

                truncated,

                binary: true

            };

        }

    }

    // Browser Mode

    async function sendBrowserRequest(settings, signal) {

        const startTime = performance.now();

        const options = {

            method: settings.method,

            headers: settings.headers,

            signal,

            credentials: "omit",

            redirect: "error",

            cache: "no-store",

            referrerPolicy: "no-referrer"

        };

        if (settings.body !== null) {

            options.body = settings.body;

        }

        const response = await fetch(
            settings.url,
            options
        );

        const result = await readLimitedResponse(response);

        let body = result.text;

        let isJson = false;

        if (!result.truncated && !result.binary && body) {

            try {

                body = JSON.stringify(
                    JSON.parse(body),
                    null,
                    4
                );

                isJson = true;

            } catch {

                // Keep original response text

            }

        }

        const headers = Array.from(
            response.headers.entries()
        ).map(([key, value]) => ({

            key,

            value

        }));

        return {

            status_code: response.status,

            status_text: response.statusText,

            response_time: Number(
                (performance.now() - startTime).toFixed(2)
            ),

            response_size: result.size,

            content_type: response.headers.get(
                "content-type"
            ) || "",

            headers,

            body,

            is_json: isJson,

            truncated: result.truncated,

            binary_response: result.binary,

            redirect_blocked: false

        };

    }

    // API Mode

    async function sendServerRequest(settings, signal) {

        const response = await fetch(API_URL, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            cache: "no-store",

            signal,

            body: JSON.stringify(settings)

        });

        const contentType = response.headers.get(
            "content-type"
        ) || "";

        if (!contentType.includes("application/json")) {

            throw new Error(
                `Server error: HTTP ${response.status}`
            );

        }

        const result = await response.json();

        if (!response.ok || !result.status) {

            throw new Error(
                result.message || "API request failed."
            );

        }

        return result.data;

    }

    // Generate cURL Command for Bash

    function shellQuote(text) {

        return "'" + String(text).replace(
            /'/g,
            "'\\''"
        ) + "'";

    }

    function generateCurl(settings) {

        const parts = [

            `curl -X ${settings.method}`,

            shellQuote(settings.url)

        ];

        const authKeyName = value("apiKeyName")
            .trim()
            .toLowerCase();

        for (const [key, val] of Object.entries(
            settings.headers
        )) {

            // Redact common sensitive headers

            const sensitive =

                /authorization|cookie|token|secret|api[-_]?key|password/i.test(key)

                || key.toLowerCase() === authKeyName;

            const headerValue = sensitive

                ? "<REPLACE_WITH_SECRET>"

                : val;

            parts.push(

                `-H ${shellQuote(`${key}: ${headerValue}`)}`

            );

        }

        if (settings.body !== null) {

            parts.push(

                `--data-raw ${shellQuote(settings.body)}`

            );

        }

        return parts.join(" \\\n    ");

    }

    // Render API Response

    function renderResponse(result) {

        lastResponse = result;

        const status = el("responseStatus");

        status.textContent =

            `${result.status_code} ${result.status_text || ""}`;

        status.className =

            result.status_code >= 400

            ? "status-error"

            : result.status_code >= 300

                ? "status-warning"

                : "status-success";

        el("responseTime").textContent =

            `${result.response_time} ms`;

        el("responseSize").textContent =

            readableSize(result.response_size);

        el("responseStats").hidden = false;

        el("responseBody").textContent =

            result.body || "(Empty response body)";

        const table = el("responseHeaders");

        table.replaceChildren();

        for (const header of result.headers) {

            const row = document.createElement("tr");

            const key = document.createElement("td");

            const val = document.createElement("td");

            key.textContent = header.key;

            val.textContent = header.value;

            row.append(key, val);

            table.appendChild(row);

        }

        if (result.truncated) {

            showMessage(
                "Response received. Preview truncated at 2 MB.",
                false
            );

        } else if (result.redirect_blocked) {

            showMessage(
                "Redirect received but not followed. Check the Location header.",
                false
            );

        } else {

            showMessage("API response received.");

        }

    }

    // Reset Response

    function resetResponse() {

        lastResponse = null;

        el("responseStats").hidden = true;

        el("responseBody").textContent =

            "Send an API request to view the response.";

        el("responseHeaders").replaceChildren();

        el("curlOutput").textContent =

            "No request generated.";

        el("apiMessage").hidden = true;

    }

    // Send API Request

    el("sendRequestBtn").onclick = async () => {

        if (busy) return;

        resetResponse();

        const controller = new AbortController();

        const timer = setTimeout(() => {

            controller.abort();

        }, REQUEST_TIMEOUT);

        setBusy(true);

        try {

            const settings = prepareRequest();

            el("curlOutput").textContent =

                generateCurl(settings);

            let result;

            if (value("processingMode") === "browser") {

                result = await sendBrowserRequest(
                    settings,
                    controller.signal
                );

            } else {

                result = await sendServerRequest(
                    settings,
                    controller.signal
                );

            }

            renderResponse(result);

        } catch (error) {

            if (error.name === "AbortError") {

                showMessage(
                    "API request timed out.",
                    false
                );

            } else if (error instanceof TypeError) {

                showMessage(
                    "Request failed. Check CORS, URL, network, SSL or redirect restrictions.",
                    false
                );

            } else {

                showMessage(error.message, false);

            }

        } finally {

            clearTimeout(timer);

            setBusy(false);

        }

    };

    // Generate cURL without Sending Request

    el("generateCurlBtn").onclick = () => {

        try {

            const settings = prepareRequest();

            el("curlOutput").textContent =

                generateCurl(settings);

            showMessage(
                "cURL generated. Review URL, body and headers for secrets before sharing."
            );

        } catch (error) {

            showMessage(error.message, false);

        }

    };

    // Clipboard

    async function copyText(text) {

        try {

            await navigator.clipboard.writeText(text);

            showMessage("Copied successfully.");

        } catch {

            showMessage(
                "Clipboard unavailable. Copy manually.",
                false
            );

        }

    }

    el("copyResponseBtn").onclick = () => {

        if (!lastResponse) {

            showMessage("Send an API request first.", false);

            return;

        }

        copyText(lastResponse.body);

    };

    el("copyCurlBtn").onclick = () => {

        if (
            el("curlOutput").textContent
            === "No request generated."
        ) {

            showMessage("Generate cURL first.", false);

            return;

        }

        copyText(el("curlOutput").textContent);

    };

    // Download Response

    el("downloadResponseBtn").onclick = () => {

        if (!lastResponse) {

            showMessage("No response available.", false);

            return;

        }

        if (lastResponse.binary_response) {

            showMessage(
                "Binary response download is not supported.",
                false
            );

            return;

        }

        const blob = new Blob(

            [lastResponse.body],

            {
                type: lastResponse.is_json

                    ? "application/json"

                    : "text/plain;charset=utf-8"
            }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = lastResponse.is_json

            ? "api-response.json"

            : "api-response.txt";

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };

    // Clear Request

    function clearRequest() {

        el("requestUrl").value = "";

        el("requestMethod").value = "GET";

        el("requestBody").value = "";

        el("bodyType").value = "none";

        el("authType").value = "none";

        el("bearerToken").value = "";

        el("authUsername").value = "";

        el("authPassword").value = "";

        el("apiKeyName").value = "X-API-Key";

        el("apiKeyValue").value = "";

        el("paramsContainer").replaceChildren();

        el("headersContainer").replaceChildren();

        el("formContainer").replaceChildren();

        addRow("paramsContainer");

        addRow(
            "headersContainer",
            "Accept",
            "application/json"
        );

        addRow("formContainer");

        updateAuth();

        updateBodyType();

        resetResponse();

    }

    el("clearRequestBtn").onclick = clearRequest;

    // Sample Request

    el("sampleRequestBtn").onclick = () => {

        clearRequest();

        el("requestUrl").value =

            "https://jsonplaceholder.typicode.com/posts/1";

        el("requestMethod").value = "GET";

    };

    clearRequest();

    updateMode();

})();