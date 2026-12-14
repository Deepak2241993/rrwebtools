(() => {

    const el = id => document.getElementById(id);

    const API = el("xmlTool").dataset.api;

    const MAX_SIZE = 1024 * 1024;

    const MAX_OUTPUT_SIZE = 5 * MAX_SIZE;

    const MAX_DEPTH = 100;

    const MAX_ELEMENTS = 20000;


    function byteSize(text) {

        return new TextEncoder().encode(text).length;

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

        const box = el("xmlMessage");

        box.textContent = message;

        box.className = success

            ? "xml-success"

            : "xml-error";

        box.hidden = false;

    }


    function resetResult() {

        el("jsonOutput").value = "";

        el("outputSize").textContent = "0 Bytes";

        el("xmlResult").hidden = true;

        el("xmlMessage").hidden = true;

    }


    function getIndent() {

        return el("indentSize").value === "tab"

            ? "\t"

            : Number(el("indentSize").value);

    }


    // Browser-side XML conversion

    function processBrowser(xmlText, minify = false) {

        // Reject DTD and entity declarations

        if (/<!DOCTYPE\b|<!ENTITY\b/i.test(xmlText)) {

            throw new Error(
                "DTD and entity declarations are not allowed."
            );

        }

        const parser = new DOMParser();

        const document = parser.parseFromString(

            xmlText,

            "application/xml"

        );

        const parserError = document.getElementsByTagNameNS(
            "http://www.mozilla.org/newlayout/xml/parsererror.xml",
            "parsererror"
        )[0];

        if (parserError) {

            throw new Error(
                parserError.textContent.slice(0, 1000)
            );

        }

        if (!document.documentElement || document.doctype) {

            throw new Error("Invalid or unsupported XML");

        }

        const stats = {

            elements: 0,

            attributes: 0,

            arrays: 0,

            max_depth: 0

        };


        function convertElement(element, depth = 1) {

            if (depth > MAX_DEPTH) {

                throw new Error(
                    "XML nesting exceeds 100 levels"
                );

            }

            stats.elements++;

            if (stats.elements > MAX_ELEMENTS) {

                throw new Error(
                    "Maximum 20,000 elements allowed"
                );

            }

            stats.max_depth = Math.max(
                stats.max_depth,
                depth
            );

            const result = Object.create(null);

            // XML attributes

            for (const attribute of element.attributes) {

                result["@" + attribute.name] =

                    attribute.value;

                stats.attributes++;

            }

            // Child nodes

            const textParts = [];

            for (const child of element.childNodes) {

                if (child.nodeType === 1) {

                    const name = child.tagName;

                    const value = convertElement(
                        child,
                        depth + 1
                    );

                    if (Object.hasOwn(result, name)) {

                        if (!Array.isArray(result[name])) {

                            result[name] = [

                                result[name]

                            ];

                            stats.arrays++;

                        }

                        result[name].push(value);

                    } else {

                        result[name] = value;

                    }

                } else if (
                    child.nodeType === 3
                    || child.nodeType === 4
                ) {

                    textParts.push(child.nodeValue);

                }

            }

            const text = textParts.join("").trim();

            if (!Object.keys(result).length) {

                return text || null;

            }

            if (text) {

                result["#text"] = text;

            }

            return result;

        }


        const root = document.documentElement;

        const data = Object.create(null);

        data[root.tagName] = convertElement(root);

        const output = JSON.stringify(

            data,

            null,

            minify ? 0 : getIndent()

        );

        return {

            valid: true,

            root_element: root.tagName,

            output: output,

            original_size: byteSize(xmlText),

            output_size: byteSize(output),

            stats: stats

        };

    }


    // Python API conversion

    async function processAPI(xmlText, minify = false) {

        const response = await fetch(API, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                xml_text: xmlText,

                indent: getIndent(),

                minify: minify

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

            let message = result.message ||

                "XML conversion failed";

            if (result.error) {

                message +=

                    ` | Line: ${result.error.line}` +

                    ` | Column: ${result.error.column}`;

            }

            throw new Error(message);

        }

        return result.data;

    }


    function renderResult(result) {

        el("jsonOutput").value = result.output;

        el("outputSize").textContent =

            readableSize(result.output_size);

        const fields = {

            rootElement: result.root_element,

            elementCount: result.stats.elements,

            attributeCount: result.stats.attributes,

            arrayCount: result.stats.arrays,

            depthCount: result.stats.max_depth

        };

        Object.entries(fields).forEach(([id, value]) => {

            el(id).textContent = value;

        });

        el("originalSize").textContent =

            `Original XML Size: ${readableSize(result.original_size)}`;

        el("convertedSize").textContent =

            `Converted JSON Size: ${readableSize(result.output_size)}`;

        const difference =

            result.original_size - result.output_size;

        const percent =

            difference / result.original_size * 100;

        el("sizeDifference").textContent =

            difference >= 0

                ? `Size Reduction: ${percent.toFixed(2)}%`

                : `Size Increase: ${Math.abs(percent).toFixed(2)}%`;

        el("xmlResult").hidden = false;

    }


    async function run(action = "convert") {

        resetResult();

        const xmlText = el("xmlInput").value;

        if (!xmlText.trim()) {

            showMessage(
                "Please enter XML data.",
                false
            );

            return;

        }

        if (byteSize(xmlText) > MAX_SIZE) {

            showMessage(
                "Maximum XML size is 1 MB.",
                false
            );

            return;

        }

        const controls = document.querySelectorAll(

            "#xmlTool button, #xmlTool select, #xmlTool textarea, #xmlTool input"

        );

        controls.forEach(control => {

            control.disabled = true;

        });

        try {

            const minify = action === "minify";

            const result =

                el("processingMode").value === "api"

                    ? await processAPI(xmlText, minify)

                    : processBrowser(xmlText, minify);

            if (byteSize(result.output) > MAX_OUTPUT_SIZE) {

                throw new Error(
                    "JSON output exceeds 5 MB"
                );

            }

            if (action === "validate") {

                showMessage(
                    "Valid XML. Conversion checks passed.",
                    true
                );

            } else {

                renderResult(result);

                showMessage(
                    "XML converted to JSON successfully.",
                    true
                );

            }

        } catch (error) {

            showMessage(error.message, false);

        } finally {

            controls.forEach(control => {

                control.disabled = false;

            });

        }

    }


    el("convertBtn").onclick = () => run("convert");

    el("minifyBtn").onclick = () => run("minify");

    el("validateBtn").onclick = () => run("validate");


    el("processingMode").onchange = () => {

        el("privacyNotice").textContent =

            el("processingMode").value === "browser"

                ? "XML is processed locally in your browser."

                : "Warning: XML will be sent to the Flask server. Do not submit confidential data.";

    };


    el("xmlInput").oninput = () => {

        resetResult();

        el("inputSize").textContent =

            readableSize(
                byteSize(el("xmlInput").value)
            );

    };


    // Sample XML

    el("sampleBtn").onclick = () => {

        el("xmlInput").value =

`<?xml version="1.0" encoding="UTF-8"?>
<employees>
    <employee id="101">
        <name>Deepak</name>
        <department>Development</department>
        <skills>
            <skill>PHP</skill>
            <skill>Laravel</skill>
            <skill>Python</skill>
            <skill>Flask</skill>
        </skills>
        <active>true</active>
    </employee>
    <employee id="102">
        <name>Rahul</name>
        <department>Testing</department>
        <active>false</active>
    </employee>
</employees>`;

        el("xmlInput").oninput();

    };


    // Clear

    el("clearBtn").onclick = () => {

        el("xmlInput").value = "";

        el("xmlFile").value = "";

        el("inputSize").textContent = "0 Bytes";

        resetResult();

    };


    // Upload XML file

    el("uploadBtn").onclick = () => {

        el("xmlFile").click();

    };


    el("xmlFile").onchange = async () => {

        const file = el("xmlFile").files[0];

        if (!file) return;

        if (file.size > MAX_SIZE) {

            showMessage(
                "Maximum file size is 1 MB.",
                false
            );

            el("xmlFile").value = "";

            return;

        }

        try {

            const buffer = await file.arrayBuffer();

            el("xmlInput").value = new TextDecoder(
                "utf-8",
                { fatal: true }
            ).decode(buffer);

            el("xmlInput").oninput();

        } catch {

            showMessage(
                "Unable to read file. Please upload UTF-8 XML.",
                false
            );

        }

        el("xmlFile").value = "";

    };


    // Copy JSON

    el("copyBtn").onclick = async () => {

        const output = el("jsonOutput").value;

        if (!output) return;

        try {

            await navigator.clipboard.writeText(output);

            showMessage(
                "JSON copied successfully.",
                true
            );

        } catch {

            showMessage(
                "Clipboard unavailable. Copy manually.",
                false
            );

        }

    };


    // Download JSON

    el("downloadBtn").onclick = () => {

        const output = el("jsonOutput").value;

        if (!output) return;

        const blob = new Blob(

            [output],

            { type: "application/json;charset=utf-8" }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = "converted.json";

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };

})();