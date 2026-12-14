const form = document.getElementById('headingForm');

let allHeadings = [];


// Get element
function getElement(id) {

    return document.getElementById(id);

}


// Create table row
function addRow(table, values) {

    const row = table.insertRow();

    values.forEach(function (value) {

        const cell = row.insertCell();

        cell.textContent =

            value === null ||
            value === undefined ||
            value === ''

                ? 'N/A'

                : String(value);

    });

    return row;

}


// Status colors
function getStatusClass(status) {

    switch (status) {

        case 'Good':
        case 'Valid':
            return 'heading-success';

        case 'High':
        case 'Empty':
        case 'Poor':
            return 'heading-danger';

        case 'Medium':
        case 'Level Skipped':
        case 'Review Required':
        case 'Needs Improvement':
            return 'heading-warning';

        case 'Low':
        case 'Info':
            return 'heading-info';

        default:
            return '';

    }

}


// Empty table message
function emptyTable(table, columns, message) {

    const row = table.insertRow();

    const cell = row.insertCell();

    cell.colSpan = columns;

    cell.textContent = message;

    cell.style.textAlign = 'center';

}


// Render heading distribution chart
function renderHeadingChart(counts) {

    const chart = getElement('headingChart');

    chart.replaceChildren();

    const maxCount = Math.max(

        1,

        ...Object.values(counts)

    );

    for (let level = 1; level <= 6; level++) {

        const tag = 'h' + level;

        const count = counts[tag] || 0;

        const row = document.createElement('div');

        row.className = 'heading-chart-row';

        const label = document.createElement('span');

        label.className = 'heading-chart-label';

        label.textContent = tag.toUpperCase();

        const track = document.createElement('div');

        track.className = 'heading-chart-track';

        const bar = document.createElement('div');

        bar.className = 'heading-chart-bar';

        bar.style.width =
            (count / maxCount * 100) + '%';

        const number = document.createElement('span');

        number.className = 'heading-chart-number';

        number.textContent = count;

        track.appendChild(bar);

        row.appendChild(label);

        row.appendChild(track);

        row.appendChild(number);

        chart.appendChild(row);

    }

}


// Render heading hierarchy tree
function renderHeadingTree(headings) {

    const tree = getElement('headingTree');

    tree.replaceChildren();

    if (headings.length === 0) {

        tree.textContent = 'No headings found';

        return;

    }

    headings.forEach(function (heading) {

        const row = document.createElement('div');

        row.className = 'heading-tree-row';

        row.style.marginLeft =
            ((heading.level - 1) * 20) + 'px';

        const tag = document.createElement('span');

        tag.className =
            'heading-tag heading-tag-' + heading.level;

        tag.textContent = heading.tag;

        const text = document.createElement('span');

        text.className = 'heading-tree-text';

        text.textContent =
            heading.text || '[Empty Heading]';

        row.appendChild(tag);

        row.appendChild(text);

        // Show hierarchy warning
        if (heading.hierarchy_status !== 'Valid') {

            const warning = document.createElement('span');

            warning.className = 'heading-warning';

            warning.textContent =
                ' — ' + heading.hierarchy_status;

            row.appendChild(warning);

        }

        tree.appendChild(row);

    });

}


// Render heading table
function renderHeadingTable(headings) {

    const table = getElement('headingTableBody');

    table.replaceChildren();

    headings.forEach(function (heading) {

        const row = addRow(table, [

            heading.position,

            heading.tag,

            heading.text || '[Empty Heading]',

            heading.length,

            heading.word_count,

            heading.status,

            heading.hierarchy_status

        ]);

        row.cells[5].className =
            getStatusClass(heading.status);

        row.cells[6].className =
            getStatusClass(heading.hierarchy_status);

    });

    if (headings.length === 0) {

        emptyTable(

            table,

            7,

            'No headings found'

        );

    }

}


// Heading filter
getElement('headingFilter').addEventListener(

    'change',

    function () {

        const selectedTag = this.value;

        const filteredHeadings =

            selectedTag === 'all'

                ? allHeadings

                : allHeadings.filter(function (heading) {

                    return heading.tag === selectedTag;

                });

        renderHeadingTable(filteredHeadings);

    }

);


// Submit form
form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = getElement('websiteUrl').value.trim();

    const loading = getElement('loading');

    const errorMessage = getElement('errorMessage');

    const headingResult = getElement('headingResult');

    const submitBtn = getElement('submitBtn');

    // Validate URL
    if (!url) {

        errorMessage.textContent =
            'Please enter a website URL';

        errorMessage.style.display = 'block';

        return;

    }

    // Reset UI
    loading.style.display = 'block';

    errorMessage.style.display = 'none';

    headingResult.style.display = 'none';

    submitBtn.disabled = true;

    submitBtn.textContent = 'Checking Headings...';

    allHeadings = [];

    try {

        // API request
        const response = await fetch(form.action, {

            method: 'POST',

            headers: {

                'Content-Type': 'application/json'

            },

            body: JSON.stringify({

                url: url

            })

        });

        const result = await response.json();

        if (!response.ok || !result.status) {

            errorMessage.textContent =

                result.message ||
                'Heading analysis failed';

            errorMessage.style.display = 'block';

            return;

        }

        const data = result.data;

        // Summary cards
        getElement('analyzedUrl').textContent =
            data.final_url;

        const score = getElement('headingScore');

        score.textContent =
            data.heading_score + '%';

        score.className =
            getStatusClass(data.status);

        getElement('totalHeadings').textContent =
            data.total_headings;

        getElement('totalFindings').textContent =
            data.total_findings;

        getElement('hierarchyIssues').textContent =
            data.hierarchy_issue_count;


        // H1-H6 counts
        for (let level = 1; level <= 6; level++) {

            getElement('h' + level + 'Count').textContent =

                data.heading_counts['h' + level] || 0;

        }


        // Distribution chart
        renderHeadingChart(data.heading_counts);


        // Summary table
        const summaryTable = getElement(
            'summaryTableBody'
        );

        summaryTable.replaceChildren();

        const fields = {

            'Original URL': data.url,

            'Final URL': data.final_url,

            'HTTP Status': data.status_code,

            'Heading SEO Score':
                data.heading_score + '%',

            'Total Headings': data.total_headings,

            'H1 Exists':
                data.h1_exists ? 'Yes' : 'No',

            'Valid H1 Exists':
                data.valid_h1_exists ? 'Yes' : 'No',

            'Multiple H1':
                data.multiple_h1 ? 'Yes' : 'No',

            'Empty Headings':
                data.empty_heading_count,

            'Duplicate Headings':
                data.duplicate_heading_count,

            'Hierarchy Issues':
                data.hierarchy_issue_count,

            'Long Headings':
                data.long_heading_count,

            'HTML Size':
                data.html_size_kb + ' KB',

            'Response Time':
                data.response_time_ms + ' ms',

            'Status': data.status

        };

        Object.entries(fields).forEach(

            function ([key, value]) {

                addRow(summaryTable, [

                    key,

                    value

                ]);

            }

        );


        // All headings
        allHeadings = data.headings || [];

        getElement('headingFilter').value = 'all';

        renderHeadingTable(allHeadings);


        // Heading hierarchy
        renderHeadingTree(allHeadings);


        // Duplicate headings
        const duplicateTable = getElement(
            'duplicateTableBody'
        );

        duplicateTable.replaceChildren();

        const duplicates =
            data.duplicate_headings || [];

        duplicates.forEach(function (heading) {

            addRow(duplicateTable, [

                heading.text,

                heading.count,

                heading.tags.join(', '),

                heading.positions.join(', ')

            ]);

        });

        if (duplicates.length === 0) {

            emptyTable(

                duplicateTable,

                4,

                'No duplicate headings detected'

            );

        }


        // Hierarchy issues
        const hierarchyTable = getElement(
            'hierarchyTableBody'
        );

        hierarchyTable.replaceChildren();

        const hierarchyIssues =
            data.hierarchy_issues || [];

        hierarchyIssues.forEach(function (issue) {

            const row = addRow(hierarchyTable, [

                issue.position,

                issue.previous_tag,

                issue.current_tag,

                issue.text,

                issue.message

            ]);

            row.cells[4].className =
                'heading-warning';

        });

        if (hierarchyIssues.length === 0) {

            emptyTable(

                hierarchyTable,

                5,

                'No heading hierarchy issues detected'

            );

        }


        // SEO findings
        const findingTable = getElement(
            'findingTableBody'
        );

        findingTable.replaceChildren();

        const findings = data.findings || [];

        findings.forEach(function (finding) {

            const row = addRow(findingTable, [

                finding.category,

                finding.severity,

                finding.message,

                finding.recommendation

            ]);

            row.cells[1].className =
                getStatusClass(finding.severity);

        });

        if (findings.length === 0) {

            emptyTable(

                findingTable,

                4,

                'No issues detected in basic heading checks'

            );

        }


        // Recommendations
        const recommendationList = getElement(
            'recommendationList'
        );

        recommendationList.replaceChildren();

        const recommendations =
            data.recommendations || [];

        recommendations.forEach(function (item) {

            const li = document.createElement('li');

            li.textContent = item;

            recommendationList.appendChild(li);

        });

        if (recommendations.length === 0) {

            const li = document.createElement('li');

            li.textContent =
                'No additional recommendations.';

            recommendationList.appendChild(li);

        }


        // Display result
        headingResult.style.display = 'block';


    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Check Headings';

    }

});