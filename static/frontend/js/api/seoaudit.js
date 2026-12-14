(() => {

    const el = id => document.getElementById(id);

    const API = el("seoAuditTool").dataset.api;

    let audit = null;

    let timer = null;


    function scoreColor(score) {

        if (score === null) return "#999999";

        if (score >= 80) return "#16a34a";

        if (score >= 50) return "#d97706";

        return "#dc2626";

    }


    function renderRows(tableId, rows) {

        const table = el(tableId);

        table.replaceChildren();

        rows.forEach(values => {

            const row = document.createElement("tr");

            values.forEach(value => {

                const cell = document.createElement("td");

                cell.textContent = value ?? "-";

                row.appendChild(cell);

            });

            table.appendChild(row);

        });

    }


    function renderScore() {

        const score = audit.seo_score;

        el("seoScore").textContent = score ?? "N/A";

        el("scoreCircle").style.background =

            `conic-gradient(
                ${scoreColor(score)} ${score ?? 0}%,
                #e5e7eb 0
            )`;

        el("scoreLabel").textContent =

            score === null ? "Not evaluated" :

            score >= 90 ? "Excellent" :

            score >= 80 ? "Good" :

            score >= 50 ? "Needs Improvement" :

            "Major Improvements Required";

        el("evaluatedWeight").textContent =

            `Evaluated category weight: ${audit.evaluated_weight}/100`;

    }


    function renderCategories() {

        const container = el("categoryScores");

        container.replaceChildren();

        const filter = el("categoryFilter");

        filter.replaceChildren(
            new Option("All Categories", "all")
        );

        audit.category_scores.forEach(item => {

            filter.add(
                new Option(
                    item.category,
                    item.category
                )
            );

            const row = document.createElement("div");

            row.className = "audit-category-row";

            const label = document.createElement("span");

            label.textContent = item.category;

            const track = document.createElement("div");

            track.className = "audit-category-track";

            const bar = document.createElement("div");

            bar.className = "audit-category-bar";

            bar.style.width =
                `${item.score ?? 0}%`;

            bar.style.background =
                scoreColor(item.score);

            const value = document.createElement("span");

            value.textContent =

                item.score === null

                ? "N/A"

                : `${item.score}%`;

            track.appendChild(bar);

            row.append(label, track, value);

            container.appendChild(row);

        });

    }


    function renderStats() {

        const container = el("websiteStats");

        container.replaceChildren();

        const stats = {

            "Total Words": audit.total_words,

            "Unique Words": audit.unique_words,

            "Total Images": audit.total_images,

            "Missing ALT": audit.missing_alt,

            "Empty ALT": audit.empty_alt,

            "Internal Links": audit.internal_links,

            "External Links": audit.external_links,

            "H1 Headings": audit.headings.h1,

            "H2 Headings": audit.headings.h2,

            "HTML Size": `${audit.html_size_kb} KB`,

            "HTML Fetch Time": `${audit.fetch_time_ms} ms`,

            "Sitemap Entries": audit.sitemap_entries,

            "Schema Types":
                audit.schema_types.join(", ") || "None detected",

            "Tested Links": audit.tested_links,

            "Broken Links": audit.broken_links.length

        };

        Object.entries(stats).forEach(([key, value]) => {

            const card = document.createElement("div");

            card.className = "audit-stat";

            const heading = document.createElement("h3");

            heading.textContent = value;

            const label = document.createElement("p");

            label.textContent = key;

            card.append(heading, label);

            container.appendChild(card);

        });

    }


    function getFilteredChecks() {

        if (!audit) return [];

        const status = el("statusFilter").value;

        const category = el("categoryFilter").value;

        const search = el("searchCheck")
            .value.toLowerCase().trim();

        const priority = {
            "Critical": 0,
            "Warning": 1,
            "Passed": 2,
            "Not Checked": 3
        };

        return audit.checks.filter(item => {

            const matchesStatus =

                status === "all"

                || item.status === status;

            const matchesCategory =

                category === "all"

                || item.category === category;

            const searchable = [

                item.category,

                item.name,

                item.value,

                item.recommendation

            ].join(" ").toLowerCase();

            return matchesStatus
                && matchesCategory
                && searchable.includes(search);

        }).sort((a, b) =>

            priority[a.status] - priority[b.status]

        );

    }


    function renderChecks() {

        const table = el("auditTable");

        table.replaceChildren();

        const checks = getFilteredChecks();

        el("resultCount").textContent =

            `Showing ${checks.length} SEO checks`;

        checks.forEach((item, index) => {

            const row = document.createElement("tr");

            const values = [

                index + 1,

                item.category,

                item.name,

                item.status,

                item.value,

                item.status === "Passed"

                    ? "-"

                    : item.recommendation || "-"

            ];

            values.forEach((value, position) => {

                const cell = document.createElement("td");

                cell.textContent = value;

                if (position === 3) {

                    cell.className =

                        "audit-status-" +

                        item.status.toLowerCase()
                            .replaceAll(" ", "-");

                }

                row.appendChild(cell);

            });

            table.appendChild(row);

        });

    }


    function renderReport() {

        const fields = {

            auditedUrl: audit.url,

            auditDuration:
                `Audit completed in ${
                    (audit.audit_time_ms / 1000).toFixed(2)
                } seconds`,

            totalChecks: audit.total_checks,

            passedChecks: audit.passed,

            warningChecks: audit.warnings,

            criticalChecks: audit.critical,

            notChecked: audit.not_checked

        };

        Object.entries(fields).forEach(([id, value]) => {

            el(id).textContent = value;

        });

        renderScore();

        renderCategories();

        renderStats();

        renderChecks();

        renderRows(

            "keywordTable",

            audit.top_keywords.map(item => [

                item.keyword,

                item.count,

                `${item.density}%`

            ])

        );

        el("targetResult").hidden =
            !audit.target_keyword;

        if (audit.target_keyword) {

            const keyword = audit.target_keyword;

            el("targetDetails").textContent =

                `${keyword.keyword} — ` +

                `${keyword.count} occurrences — ` +

                `${keyword.density}% density`;

        }

        el("brokenLinkSection").hidden =

            audit.broken_links.length === 0;

        renderRows(

            "brokenLinkTable",

            audit.broken_links.map(item => [

                item.url,

                item.status

            ])

        );

        el("auditResult").hidden = false;

    }


    el("auditForm").addEventListener(

        "submit",

        async event => {

            event.preventDefault();

            const button = el("auditBtn");

            button.disabled = true;

            button.textContent = "Auditing...";

            el("errorMessage").textContent = "";

            el("auditResult").hidden = true;

            el("auditLoading").hidden = false;

            audit = null;

            const start = Date.now();

            el("elapsedTime").textContent =
                "Elapsed time: 0 seconds";

            timer = setInterval(() => {

                const seconds = Math.floor(
                    (Date.now() - start) / 1000
                );

                el("elapsedTime").textContent =

                    `Elapsed time: ${seconds} seconds`;

            }, 1000);

            try {

                const response = await fetch(API, {

                    method: "POST",

                    headers: {

                        "Content-Type": "application/json"

                    },

                    body: JSON.stringify({

                        url: el("websiteUrl").value.trim(),

                        target_keyword:
                            el("targetKeyword").value.trim(),

                        check_links:
                            el("checkLinks").checked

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

                        result.message || "SEO audit failed"

                    );

                }

                audit = result.data;

                renderReport();

            } catch (error) {

                el("errorMessage").textContent =
                    error.message;

            } finally {

                clearInterval(timer);

                el("auditLoading").hidden = true;

                button.disabled = false;

                button.textContent = "Start SEO Audit";

            }

        }

    );


    el("statusFilter").onchange = renderChecks;

    el("categoryFilter").onchange = renderChecks;

    el("searchCheck").oninput = renderChecks;


    el("csvBtn").onclick = () => {

        if (!audit) return;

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

            ["Website", audit.url],

            ["SEO Score", audit.seo_score],

            ["Passed", audit.passed],

            ["Warnings", audit.warnings],

            ["Critical", audit.critical],

            [],

            [
                "Category",
                "Check",
                "Status",
                "Result",
                "Recommendation"
            ],

            ...audit.checks.map(item => [

                item.category,

                item.name,

                item.status,

                item.value,

                item.recommendation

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

        link.download = "seo-audit-report.csv";

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };


    el("pdfBtn").onclick = () => {

        if (!audit) return;

        const oldStatus = el("statusFilter").value;

        const oldCategory = el("categoryFilter").value;

        const oldSearch = el("searchCheck").value;

        el("statusFilter").value = "all";

        el("categoryFilter").value = "all";

        el("searchCheck").value = "";

        renderChecks();

        window.print();

        el("statusFilter").value = oldStatus;

        el("categoryFilter").value = oldCategory;

        el("searchCheck").value = oldSearch;

        renderChecks();

    };

})();