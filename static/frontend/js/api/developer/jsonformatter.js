(() => {

    const el = id => document.getElementById(id);

    const API = el("jsonTool").dataset.api;

    const MAX_SIZE = 1024 * 1024;

    const MAX_TREE_NODES = 5000;

    const MAX_TREE_DEPTH = 100;

    let output = "";

    let treeData = null;

    let treeNodes = 0;

    let treeLimited = false;


    function byteSize(text) {

        return new TextEncoder()
            .encode(text).length;

    }


    function readableSize(bytes) {

        if (bytes < 1024) {

            return `${bytes} Bytes`;

        }

        if (bytes < 1024 * 1024) {

            return `${(bytes / 1024).toFixed(2)} KB`;

        }

        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;

    }


    function showMessage(message, success) {

        const box = el("jsonMessage");

        box.textContent = message;

        box.className = success

            ? "json-success"

            : "json-error";

        box.hidden = false;

    }


    function resetResult() {

        output = "";

        treeData = null;

        el("jsonOutput").replaceChildren();

        el("jsonTree").replaceChildren();

        el("outputSize").textContent = "0 Bytes";

        el("jsonResult").hidden = true;

        el("jsonMessage").hidden = true;

        el("treeSearch").value = "";

    }


    function getIndent() {

        return el("indentSize").value === "tab"

            ? "\t"

            : Number(el("indentSize").value);

    }


    function sortObject(value) {

        if (Array.isArray(value)) {

            return value.map(sortObject);

        }

        if (value !== null && typeof value === "object") {

            const result = Object.create(null);

            Object.keys(value).sort().forEach(key => {

                result[key] = sortObject(value[key]);

            });

            return result;

        }

        return value;

    }


    function getStats(data) {

        const stats = {

            objects: 0,

            arrays: 0,

            keys: 0,

            strings: 0,

            numbers: 0,

            booleans: 0,

            null_values: 0,

            max_depth: 0

        };

        const stack = [[data, 0]];

        while (stack.length) {

            const [value, depth] = stack.pop();

            stats.max_depth = Math.max(
                stats.max_depth,
                depth
            );

            if (value === null) {

                stats.null_values++;

            } else if (Array.isArray(value)) {

                stats.arrays++;

                value.forEach(item => {

                    stack.push([item, depth + 1]);

                });

            } else if (typeof value === "object") {

                stats.objects++;

                stats.keys += Object.keys(value).length;

                Object.values(value).forEach(item => {

                    stack.push([item, depth + 1]);

                });

            } else if (typeof value === "string") {

                stats.strings++;

            } else if (typeof value === "number") {

                if (!Number.isFinite(value)) {

                    throw new Error(
                        "Number exceeds supported range"
                    );

                }

                if (
                    Number.isInteger(value)
                    && !Number.isSafeInteger(value)
                ) {

                    throw new Error(
                        "Large integer detected. Use API Mode."
                    );

                }

                stats.numbers++;

            } else if (typeof value === "boolean") {

                stats.booleans++;

            }

        }

        return stats;

    }


    function processBrowser(text, action) {

        let data = JSON.parse(text);

        const stats = getStats(data);

        if (stats.max_depth > MAX_TREE_DEPTH) {

            throw new Error(
                "JSON nesting exceeds 100 levels"
            );

        }

        if (el("sortKeys").checked) {

            data = sortObject(data);

        }

        let formatted;

        if (action === "minify") {

            formatted = JSON.stringify(data);

        } else if (action === "validate") {

            formatted = text;

        } else {

            formatted = JSON.stringify(
                data,
                null,
                getIndent()
            );

        }

        return {

            output: formatted,

            original_size: byteSize(text),

            output_size: byteSize(formatted),

            stats: stats

        };

    }


    async function processAPI(text, action) {

        const response = await fetch(API, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                json_text: text,

                action: action,

                indent: getIndent(),

                sort_keys: el("sortKeys").checked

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

            let message = result.message || "Invalid JSON";

            if (result.error) {

                message +=

                    ` | Line: ${result.error.line}` +

                    ` | Column: ${result.error.column}`;

            }

            throw new Error(message);

        }

        return result.data;

    }


    function highlightJSON(text) {

        const container = el("jsonOutput");

        container.replaceChildren();

        const pattern =
            /"(?:\\.|[^"\\])*"\s*:|"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\btrue\b|\bfalse\b|\bnull\b/g;

        let previous = 0;

        let count = 0;

        const fragment = document.createDocumentFragment();

        for (const match of text.matchAll(pattern)) {

            if (++count > 30000) {

                container.textContent = text;

                return;

            }

            fragment.appendChild(

                document.createTextNode(
                    text.slice(previous, match.index)
                )

            );

            const token = match[0];

            const span = document.createElement("span");

            span.textContent = token;

            if (token.startsWith('"')) {

                span.className = token.trim().endsWith(":")

                    ? "json-key"

                    : "json-string";

            } else if (token === "null") {

                span.className = "json-null";

            } else if (
                token === "true"
                || token === "false"
            ) {

                span.className = "json-boolean";

            } else {

                span.className = "json-number";

            }

            fragment.appendChild(span);

            previous = match.index + token.length;

        }

        fragment.appendChild(

            document.createTextNode(
                text.slice(previous)
            )

        );

        container.appendChild(fragment);

    }


    function createTreeNode(key, value, depth = 0) {

        if (
            treeNodes >= MAX_TREE_NODES
            || depth > MAX_TREE_DEPTH
        ) {

            treeLimited = true;

            return null;

        }

        treeNodes++;

        const isObject =

            value !== null

            && typeof value === "object";

        if (isObject) {

            const details = document.createElement("details");

            details.className = "json-tree-node";

            details.open = depth < 2;

            const summary = document.createElement("summary");

            const count = Object.keys(value).length;

            const type = Array.isArray(value)

                ? `Array (${count})`

                : `Object (${count})`;

            summary.textContent = `${key}: ${type}`;

            details.appendChild(summary);

            const children = document.createElement("div");

            children.className = "json-tree-children";

            for (const [childKey, childValue] of Object.entries(value)) {

                const child = createTreeNode(
                    childKey,
                    childValue,
                    depth + 1
                );

                if (child) {

                    children.appendChild(child);

                }

                if (treeNodes >= MAX_TREE_NODES) {

                    treeLimited = true;

                    break;

                }

            }

            details.appendChild(children);

            return details;

        }

        const row = document.createElement("div");

        row.className = "json-tree-leaf";

        const label = document.createElement("span");

        label.className = "json-key";

        label.textContent = `${key}: `;

        const content = document.createElement("span");

        content.textContent = JSON.stringify(value);

        content.className =

            value === null ? "json-null" :

            typeof value === "string" ? "json-string" :

            typeof value === "boolean" ? "json-boolean" :

            "json-number";

        row.append(label, content);

        return row;

    }


    function renderTree() {

        const tree = el("jsonTree");

        tree.replaceChildren();

        treeNodes = 0;

        treeLimited = false;

        const root = createTreeNode(
            "root",
            treeData
        );

        if (root) {

            tree.appendChild(root);

        }

        el("treeNotice").textContent = treeLimited

            ? "Tree preview limited to 5,000 nodes and 100 levels."

            : "";

    }


    function renderStats(result) {

        const stats = result.stats;

        const fields = {

            objectCount: stats.objects,

            arrayCount: stats.arrays,

            keyCount: stats.keys,

            stringCount: stats.strings,

            numberCount: stats.numbers,

            booleanCount: stats.booleans,

            nullCount: stats.null_values,

            depthCount: stats.max_depth

        };

        Object.entries(fields).forEach(([id, value]) => {

            el(id).textContent = value;

        });

        el("originalSize").textContent =

            `Original Size: ${readableSize(result.original_size)}`;

        el("formattedSize").textContent =

            `Output Size: ${readableSize(result.output_size)}`;

        const difference =

            result.original_size - result.output_size;

        const percent =

            difference / result.original_size * 100;

        el("compressionSize").textContent =

            difference >= 0

                ? `Size Reduction: ${percent.toFixed(2)}%`

                : `Size Increase: ${Math.abs(percent).toFixed(2)}%`;

    }


    async function run(action) {

        resetResult();

        const text = el("jsonInput").value;

        if (!text.trim()) {

            showMessage(
                "Please enter JSON data.",
                false
            );

            return;

        }

        if (byteSize(text) > MAX_SIZE) {

            showMessage(
                "Maximum JSON size is 1 MB.",
                false
            );

            return;

        }

        const controls = document.querySelectorAll(
            "#jsonTool button, #jsonTool select, #jsonTool input, #jsonTool textarea"
        );

        controls.forEach(control => {

            control.disabled = true;

        });

        try {

            const result =

                el("processingMode").value === "api"

                    ? await processAPI(text, action)

                    : processBrowser(text, action);

            output = result.output;

            if (byteSize(output) > 5 * MAX_SIZE) {

                throw new Error(
                    "Formatted output exceeds 5 MB"
                );

            }

            highlightJSON(output);

            el("outputSize").textContent =

                readableSize(result.output_size);

            renderStats(result);

            try {

                treeData = JSON.parse(output);

                getStats(treeData);

                renderTree();

            } catch {

                el("jsonTree").replaceChildren();

                el("treeNotice").textContent =

                    "Tree preview unavailable for this JSON.";

            }

            el("jsonResult").hidden = false;

            showMessage(

                action === "validate"

                    ? "Valid JSON syntax."

                    : "JSON processed successfully.",

                true

            );

        } catch (error) {

            resetResult();

            showMessage(
                error.message,
                false
            );

        } finally {

            controls.forEach(control => {

                control.disabled = false;

            });

        }

    }


    el("formatBtn").onclick = () => run("format");

    el("validateBtn").onclick = () => run("validate");

    el("minifyBtn").onclick = () => run("minify");


    el("processingMode").onchange = () => {

        el("privacyNotice").textContent =

            el("processingMode").value === "browser"

                ? "JSON is processed locally in your browser."

                : "Warning: JSON will be sent to the Flask server. Do not submit secrets.";

    };


    el("jsonInput").oninput = () => {

        resetResult();

        el("inputSize").textContent = readableSize(

            byteSize(el("jsonInput").value)

        );

    };


    el("sampleBtn").onclick = () => {

        el("jsonInput").value = JSON.stringify({

            name: "Deepak",

            profession: "Software Developer",

            skills: [

                "PHP",

                "Laravel",

                "Python",

                "Flask",

                "Node.js"

            ],

            experience: 6,

            active: true,

            company: {

                name: "RR Web Development",

                website: "https://rrwebdevelopment.in/"

            },

            address: null

        });

        el("jsonInput").oninput();

    };


    el("clearBtn").onclick = () => {

        el("jsonInput").value = "";

        el("jsonFile").value = "";

        el("inputSize").textContent = "0 Bytes";

        resetResult();

    };


    el("uploadBtn").onclick = () => {

        el("jsonFile").click();

    };


    el("jsonFile").onchange = async () => {

        const file = el("jsonFile").files[0];

        if (!file) return;

        if (file.size > MAX_SIZE) {

            showMessage(
                "Maximum file size is 1 MB.",
                false
            );

            el("jsonFile").value = "";

            return;

        }

        try {

            el("jsonInput").value = await file.text();

            el("jsonInput").oninput();

        } catch {

            showMessage(
                "Unable to read JSON file.",
                false
            );

        }

        el("jsonFile").value = "";

    };


    el("copyBtn").onclick = async () => {

        if (!output) return;

        try {

            await navigator.clipboard.writeText(output);

            showMessage(
                "JSON copied successfully.",
                true
            );

        } catch {

            showMessage(
                "Clipboard unavailable. Select and copy manually.",
                false
            );

        }

    };


    el("downloadBtn").onclick = () => {

        if (!output) return;

        const blob = new Blob(

            [output],

            { type: "application/json;charset=utf-8" }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = "formatted.json";

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };


    el("expandBtn").onclick = () => {

        el("jsonTree").querySelectorAll("details")

            .forEach(item => {

                item.open = true;

            });

    };


    el("collapseBtn").onclick = () => {

        el("jsonTree").querySelectorAll("details")

            .forEach(item => {

                item.open = false;

            });

    };


    el("treeSearch").oninput = () => {

        const search = el("treeSearch")
            .value.toLowerCase().trim();

        const tree = el("jsonTree");

        tree.querySelectorAll(
            "summary, .json-tree-leaf"
        ).forEach(item => {

            const match =

                search !== ""

                && item.textContent.toLowerCase()
                    .includes(search);

            item.classList.toggle(
                "json-search-match",
                match
            );

            if (match) {

                let parent = item.parentElement;

                while (parent && parent !== tree) {

                    if (parent.tagName === "DETAILS") {

                        parent.open = true;

                    }

                    parent = parent.parentElement;

                }

            }

        });

    };

})();