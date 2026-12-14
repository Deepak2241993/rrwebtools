(() => {

    const el = id => document.getElementById(id);

    const API = el("imageAltTool").dataset.api;

    let analysis = null;


    function getFilteredImages() {

        if (!analysis) return [];

        const filter = el("statusFilter").value;

        const search = el("searchImage")
            .value.toLowerCase().trim();

        return analysis.images.filter(item => {

            let matches = true;

            switch (filter) {

                case "all":
                    break;

                case "duplicate":
                    matches = item.issues.includes(
                        "Duplicate ALT text"
                    );
                    break;

                case "long":
                    matches = item.alt_length > 125;
                    break;

                case "generic":
                    matches = item.issues.includes(
                        "Generic ALT text"
                    );
                    break;

                case "issues":
                    matches = item.issues.length > 0;
                    break;

                default:
                    matches = item.status === filter;

            }

            const searchable = [

                item.image_url,

                item.alt,

                item.filename,

                item.issues.join(" ")

            ].join(" ").toLowerCase();

            return matches && searchable.includes(search);

        });

    }


    function renderTable() {

        const table = el("imageTable");

        table.replaceChildren();

        const images = getFilteredImages();

        el("resultCount").textContent =
            `Showing ${images.length} images`;

        images.forEach(item => {

            const row = document.createElement("tr");

            const values = [

                item.id,

                item.image_url || "-",

                item.alt || "-",

                item.status,

                item.type,

                item.issues.join("; ") || "No basic issues",

                item.suggested_alt || "-"

            ];

            values.forEach((value, index) => {

                const cell = document.createElement("td");

                cell.textContent = value;

                if (index === 3) {

                    cell.className =
                        `alt-status-${item.status.toLowerCase()}`;

                }

                row.appendChild(cell);

            });

            table.appendChild(row);

        });

    }


    function renderRecommendations(items) {

        const list = el("recommendations");

        list.replaceChildren();

        items.forEach(item => {

            const li = document.createElement("li");

            li.textContent = item;

            list.appendChild(li);

        });

    }


    el("imageAltForm").addEventListener(

        "submit",

        async event => {

            event.preventDefault();

            const button = el("checkBtn");

            button.disabled = true;

            button.textContent = "Analyzing...";

            el("errorMessage").textContent = "";

            el("imageAltResult").hidden = true;

            analysis = null;

            try {

                const response = await fetch(API, {

                    method: "POST",

                    headers: {

                        "Content-Type": "application/json"

                    },

                    body: JSON.stringify({

                        url: el("websiteUrl").value.trim(),

                        target_keyword:
                            el("targetKeyword").value.trim()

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

                    totalImages: analysis.total_images,

                    presentAlt: analysis.present_alt,

                    missingAlt: analysis.missing_alt,

                    emptyAlt: analysis.empty_alt,

                    duplicateAlt: analysis.duplicate_alt,

                    longAlt: analysis.long_alt,

                    genericAlt: analysis.generic_alt,

                    lazyImages: analysis.lazy_images,

                    internalImages: analysis.internal_images,

                    externalImages: analysis.external_images,

                    keywordMatches: analysis.target_keyword
                        ? analysis.keyword_matches
                        : "N/A"

                };

                Object.entries(fields).forEach(([id, value]) => {

                    el(id).textContent = value;

                });

                const score = analysis.coverage_score;

                el("coverageScore").textContent =
                    score === null ? "N/A" : `${score}%`;

                el("coverageBar").style.width =
                    `${score ?? 0}%`;

                el("coverageDetails").textContent =

                    score === null

                    ? "No images found."

                    : `${score}% have an ALT attribute. ` +
                      `${analysis.descriptive_coverage}% have non-empty ALT text.`;

                el("analysisNotice").textContent =

                    analysis.truncated

                    ? `Analyzed ${analysis.total_images} of ${analysis.discovered} images.`

                    : `Analysis completed: ${analysis.url}`;

                renderTable();

                renderRecommendations(
                    analysis.recommendations
                );

                el("imageAltResult").hidden = false;

            } catch (error) {

                el("errorMessage").textContent =
                    error.message;

            } finally {

                button.disabled = false;

                button.textContent = "Analyze Images";

            }

        }

    );


    el("statusFilter").onchange = renderTable;

    el("searchImage").oninput = renderTable;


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

                "Image URL",

                "ALT Text",

                "ALT Length",

                "Status",

                "Type",

                "Title",

                "Width",

                "Height",

                "Lazy Loaded",

                "Keyword Found",

                "Issues",

                "Suggested ALT"

            ],

            ...getFilteredImages().map(item => [

                item.image_url,

                item.alt,

                item.alt_length,

                item.status,

                item.type,

                item.title,

                item.width,

                item.height,

                item.lazy_loaded,

                item.keyword_found,

                item.issues.join("; "),

                item.suggested_alt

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

        link.download = "image-alt-report.csv";

        link.click();

        setTimeout(() => URL.revokeObjectURL(url), 1000);

    };

})();