(() => {

    const el = id => document.getElementById(id);

    const API = el("ogTool").dataset.api;

    let analysis = null;

    let platform = "facebook";


    function getFilteredTags() {

        if (!analysis) return [];

        const type = el("tagType").value;

        const filter = el("statusFilter").value;

        const search = el("searchTag")
            .value.toLowerCase().trim();

        return analysis[type].filter(item => {

            const matchesStatus =

                filter === "all"

                || item.status === filter

                || (
                    filter === "duplicate"
                    && item.count > 1
                );

            const searchable = [

                item.tag,

                item.values.join(" "),

                item.issues.join(" ")

            ].join(" ").toLowerCase();

            return matchesStatus
                && searchable.includes(search);

        });

    }


    function renderTags() {

        const table = el("tagTable");

        table.replaceChildren();

        const tags = getFilteredTags();

        el("resultCount").textContent =
            `Showing ${tags.length} tags`;

        tags.forEach((item, index) => {

            const row = document.createElement("tr");

            const values = [

                index + 1,

                item.tag,

                item.values.join(" | ") || "-",

                item.status,

                item.count,

                item.issues.join("; ") || "-"

            ];

            values.forEach((value, position) => {

                const cell = document.createElement("td");

                cell.textContent = value;

                if (position === 3) {

                    cell.className =
                        `og-status-${item.status.toLowerCase()}`;

                }

                row.appendChild(cell);

            });

            table.appendChild(row);

        });

    }


    function renderPreview() {

        if (!analysis) return;

        const preview = platform === "twitter"

            ? analysis.twitter_preview

            : analysis.preview;

        el("socialPreview").className =
            `social-preview ${platform}`;

        el("previewDomain").textContent =
            preview.domain || "";

        el("previewTitle").textContent =
            preview.title || "No title available";

        el("previewDescription").textContent =
            preview.description || "No description available";

        const image = el("previewImage");

        const placeholder = el("imagePlaceholder");

        if (
            preview.image
            && preview.image.startsWith(
                "data:image/jpeg;base64,"
            )
        ) {

            image.src = preview.image;

            image.hidden = false;

            placeholder.hidden = true;

        } else {

            image.removeAttribute("src");

            image.hidden = true;

            placeholder.hidden = false;

        }

    }


    function renderImageAnalysis() {

        if (!analysis) return;

        const image = analysis[
            el("imageType").value
        ];

        const table = el("imageTable");

        table.replaceChildren();

        const values = {

            "Image URL":
                image.url || "Missing",

            "Availability":
                image.available ? "Available" : "Unavailable",

            "HTTP Status":
                image.http_status ?? "N/A",

            "Content Type":
                image.content_type || "N/A",

            "Image Format":
                image.format || "N/A",

            "Dimensions":
                image.width && image.height
                    ? `${image.width} × ${image.height} px`
                    : "N/A",

            "File Size":
                image.size_kb !== null
                    ? `${image.size_kb} KB`
                    : "N/A",

            "HTTPS":
                image.http_status === null
                    ? "Unknown"
                    : image.https ? "Yes" : "No",

            "Response Time":
                image.response_time_ms !== null
                    ? `${image.response_time_ms} ms`
                    : "N/A",

            "Issues":
                image.issues.join("; ") || "No basic issues"

        };

        Object.entries(values).forEach(([key, value]) => {

            const row = document.createElement("tr");

            const heading = document.createElement("th");

            const cell = document.createElement("td");

            heading.textContent = key;

            cell.textContent = value;

            row.append(heading, cell);

            table.appendChild(row);

        });

    }


    function renderRecommendations(items) {

        const list = el("recommendations");

        list.replaceChildren();

        const messages = items.length

            ? items

            : ["No basic Open Graph issues detected."];

        messages.forEach(item => {

            const li = document.createElement("li");

            li.textContent = item;

            list.appendChild(li);

        });

    }


    document.querySelectorAll(
        "#ogTool [data-platform]"
    ).forEach(button => {

        button.addEventListener("click", () => {

            platform = button.dataset.platform;

            document.querySelectorAll(
                "#ogTool [data-platform]"
            ).forEach(item => {

                item.classList.toggle(
                    "active",
                    item === button
                );

            });

            renderPreview();

        });

    });


    el("ogForm").addEventListener(

        "submit",

        async event => {

            event.preventDefault();

            const button = el("checkBtn");

            button.disabled = true;

            button.textContent = "Analyzing...";

            el("errorMessage").textContent = "";

            el("ogResult").hidden = true;

            analysis = null;

            try {

                const response = await fetch(API, {

                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({

                        url: el("websiteUrl").value.trim()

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
                        result.message || "Analysis failed"
                    );

                }

                analysis = result.data;

                const fields = {

                    totalTags: analysis.total_tags,

                    presentTags: analysis.present_tags,

                    missingTags: analysis.missing_tags,

                    emptyTags: analysis.empty_tags,

                    duplicateTags: analysis.duplicate_tags,

                    coverageScore:
                        `${analysis.coverage_score}%`,

                    canonicalUrl:
                        analysis.canonical || "Missing",

                    openGraphUrl:
                        analysis.og_url || "Missing",

                    analyzedUrl:
                        `Analyzed URL: ${analysis.url}`

                };

                Object.entries(fields).forEach(([id, value]) => {

                    el(id).textContent = value;

                });

                el("coverageBar").style.width =
                    `${analysis.coverage_score}%`;

                el("coverageDetails").textContent =

                    `${analysis.required_present} of ` +

                    `${analysis.required_total} required tags present.`;

                el("generatedHtml").value =
                    analysis.generated_html;

                renderTags();

                renderPreview();

                renderImageAnalysis();

                renderRecommendations(
                    analysis.recommendations
                );

                el("ogResult").hidden = false;

            } catch (error) {

                el("errorMessage").textContent =
                    error.message;

            } finally {

                button.disabled = false;

                button.textContent =
                    "Analyze Open Graph";

            }

        }

    );


    el("tagType").onchange = renderTags;

    el("statusFilter").onchange = renderTags;

    el("searchTag").oninput = renderTags;

    el("imageType").onchange = renderImageAnalysis;


    el("copyBtn").onclick = async () => {

        try {

            await navigator.clipboard.writeText(
                el("generatedHtml").value
            );

            el("copyBtn").textContent = "Copied!";

            setTimeout(() => {

                el("copyBtn").textContent =
                    "Copy HTML Code";

            }, 1500);

        } catch {

            el("generatedHtml").select();

            alert("Please press Ctrl+C to copy the code.");

        }

    };


    el("csvBtn").onclick = () => {

        const escapeCSV = value => {

            let text = String(value ?? "");

            if (
                /^\s*[=+\-@]/.test(text)
                || /^[\t\r\n]/.test(text)
            ) {

                text = "'" + text;

            }

            return '"' + text.replace(/"/g, '""') + '"';

        };

        const rows = [

            [
                "Tag",
                "Value",
                "Status",
                "Count",
                "Length",
                "Required",
                "Issues"
            ],

            ...getFilteredTags().map(item => [

                item.tag,

                item.values.join(" | "),

                item.status,

                item.count,

                item.length,

                item.required,

                item.issues.join("; ")

            ])

        ];

        const csv = rows.map(row =>

            row.map(escapeCSV).join(",")

        ).join("\r\n");

        const blob = new Blob(

            ["\uFEFF", csv],

            { type: "text/csv;charset=utf-8" }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = "open-graph-report.csv";

        link.click();

        setTimeout(() => URL.revokeObjectURL(url), 1000);

    };

})();