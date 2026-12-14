const el = id => document.getElementById(id);

const API = el("robotsTool").dataset.api;

let robotsContent = "";


el("userAgent").onchange = () => {

    el("customAgent").hidden =
        el("userAgent").value !== "custom";

};


function renderRows(id, rows) {

    const table = el(id);

    table.replaceChildren();

    rows.forEach(values => {

        const row = document.createElement("tr");

        values.forEach(value => {

            const cell = document.createElement("td");

            cell.textContent = value ?? "-";

            if (value === "Allowed") {

                cell.className = "robots-allowed";

            }

            if (value === "Blocked") {

                cell.className = "robots-blocked";

            }

            row.appendChild(cell);

        });

        table.appendChild(row);

    });

}


function renderList(id, items, emptyMessage) {

    const list = el(id);

    list.replaceChildren();

    if (!items.length) {

        items = [emptyMessage];

    }

    items.forEach(item => {

        const li = document.createElement("li");

        li.textContent = item;

        list.appendChild(li);

    });

}


function accessStatus(value) {

    if (value === true) return "Allowed";

    if (value === false) return "Blocked";

    return "Unknown";

}


el("robotsForm").addEventListener(
    "submit",
    async event => {

        event.preventDefault();

        const button = el("checkBtn");

        button.disabled = true;

        button.textContent = "Checking...";

        el("errorMessage").textContent = "";

        el("robotsResult").hidden = true;

        try {

            const userAgent =
                el("userAgent").value === "custom"
                    ? el("customAgent").value.trim()
                    : el("userAgent").value;

            const response = await fetch(API, {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({

                    url: el("websiteUrl").value.trim(),

                    test_path:
                        el("testPath").value.trim() || "/",

                    user_agent: userAgent

                })

            });

            const contentType =
                response.headers.get("content-type") || "";

            if (!contentType.includes("application/json")) {

                console.error(await response.text());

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

            const data = result.data;

            robotsContent = data.content || "";

            el("availability").textContent =
                data.available ? "Found" : "Unavailable";

            el("httpStatus").textContent =
                data.status_code;

            el("allowCount").textContent =
                data.allow_count;

            el("disallowCount").textContent =
                data.disallow_count;

            el("sitemapCount").textContent =
                data.sitemaps.length;

            el("responseTime").textContent =
                `${data.response_time_ms} ms`;

            el("robotsUrl").textContent =
                data.final_url;

            el("robotsPreview").value =
                robotsContent;

            const testResult = el("testResult");

            testResult.textContent =
                `${data.selected_user_agent}: ` +
                `${accessStatus(data.test_result)} — ` +
                data.test_url;

            testResult.className =
                data.test_result === true
                    ? "robots-test allowed"
                    : data.test_result === false
                        ? "robots-test blocked"
                        : "robots-test unknown";

            renderRows(
                "botTable",

                data.bot_checks.map((item, index) => [

                    index + 1,

                    item.user_agent,

                    accessStatus(item.allowed),

                    item.crawl_delay === null
                        ? "Not specified"
                        : `${item.crawl_delay} sec`

                ])
            );

            renderRows(
                "directiveTable",

                data.directives.map(item => [

                    item.line,

                    item.directive,

                    item.value

                ])
            );

            renderList(
                "sitemapList",
                data.sitemaps,
                "No sitemap declared"
            );

            renderList(
                "warningList",

                data.warnings.map(item =>
                    `Line ${item.line}: ${item.message}`
                ),

                "No syntax warnings detected"
            );

            renderList(
                "recommendationList",
                data.recommendations,
                "No additional recommendations"
            );

            el("downloadBtn").disabled =
                !data.available || data.truncated;

            el("copyBtn").disabled =
                !data.available;

            el("robotsResult").hidden = false;

        } catch (error) {

            el("errorMessage").textContent =
                error.message;

        } finally {

            button.disabled = false;

            button.textContent = "Check Robots.txt";

        }

    }
);


el("downloadBtn").onclick = () => {

    const blob = new Blob(
        [robotsContent],
        { type: "text/plain;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;

    link.download = "robots.txt";

    link.click();

    setTimeout(() => URL.revokeObjectURL(url), 1000);

};


el("copyBtn").onclick = async () => {

    try {

        await navigator.clipboard.writeText(
            robotsContent
        );

        el("copyBtn").textContent = "Copied!";

        setTimeout(() => {

            el("copyBtn").textContent = "Copy Content";

        }, 2000);

    } catch (error) {

        el("errorMessage").textContent =
            "Unable to copy content";

    }

};