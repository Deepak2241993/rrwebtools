const form = document.getElementById('metaForm');


// Get element by ID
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
                : value;

    });

    return row;

}


// Status color
function getStatusClass(status) {

    switch (status) {

        case 'Present':
        case 'Good':
            return 'meta-success';

        case 'Missing':
        case 'High':
            return 'meta-danger';

        case 'Too Short':
        case 'Too Long':
        case 'Medium':
            return 'meta-warning';

        case 'Low':
        case 'Info':
            return 'meta-info';

        default:
            return '';

    }

}


// Render meta tags
function renderTags(table, tags) {

    table.replaceChildren();

    tags.forEach(function (tag) {

        const row = addRow(table, [

            tag.name,

            tag.value,

            tag.length,

            tag.status

        ]);

        row.cells[3].className =
            getStatusClass(tag.status);

    });

}


// Render title and description
function renderLength(table, name, data) {

    const row = addRow(table, [

        name,

        data.value,

        data.length,

        data.recommended_length,

        data.status

    ]);

    row.cells[4].className =
        getStatusClass(data.status);

}


// Empty table message
function emptyTable(table, columns, message) {

    const row = table.insertRow();

    const cell = row.insertCell();

    cell.colSpan = columns;

    cell.textContent = message;

    cell.style.textAlign = 'center';

}


// Submit form
form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = getElement(
        'websiteUrl'
    ).value.trim();

    const loading = getElement('loading');

    const errorMessage = getElement(
        'errorMessage'
    );

    const metaResult = getElement(
        'metaResult'
    );

    const submitBtn = getElement(
        'submitBtn'
    );

    if (!url) {

        errorMessage.textContent =
            'Please enter a website URL';

        errorMessage.style.display = 'block';

        return;

    }

    loading.style.display = 'block';

    errorMessage.style.display = 'none';

    metaResult.style.display = 'none';

    submitBtn.disabled = true;

    submitBtn.textContent = 'Checking Meta Tags...';


    try {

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
                result.message || 'Meta tag check failed';

            errorMessage.style.display = 'block';

            return;

        }

        const data = result.data;


        // Summary cards

        getElement('analyzedUrl').textContent =
            data.final_url;

        getElement('seoScore').textContent =
            data.seo_score + '%';

        getElement('totalTags').textContent =
            data.total_tags;

        getElement('presentCount').textContent =
            data.present_count;

        getElement('missingCount').textContent =
            data.missing_count;


        // Search preview

        getElement('previewUrl').textContent =
            data.final_url;

        getElement('previewTitle').textContent =
            data.title.value || 'Title Missing';

        getElement('previewDescription').textContent =
            data.description.value || 'Description Missing';


        // Title and description analysis

        const lengthTable = getElement(
            'lengthTableBody'
        );

        lengthTable.replaceChildren();

        renderLength(

            lengthTable,

            'Title',

            data.title

        );

        renderLength(

            lengthTable,

            'Meta Description',

            data.description

        );


        // Basic meta tags

        renderTags(

            getElement('metaTableBody'),

            data.meta_tags || []

        );


        // Open Graph tags

        renderTags(

            getElement('ogTableBody'),

            data.open_graph || []

        );


        // Twitter tags

        renderTags(

            getElement('twitterTableBody'),

            data.twitter_tags || []

        );


        // Additional information

        const summaryTable = getElement(
            'summaryTableBody'
        );

        summaryTable.replaceChildren();

        const fields = {

            'Original URL': data.url,

            'Final URL': data.final_url,

            'HTTP Status': data.status_code,

            'Canonical URL': data.canonical,

            'Meta Robots': data.robots,

            'X-Robots-Tag': data.x_robots_tag,

            'H1 Count': data.h1_count,

            'H1 Headings':
                (data.h1_headings || []).join(' | '),

            'HTML Size':
                data.html_size_kb + ' KB',

            'Response Time':
                data.response_time_ms + ' ms'

        };

        Object.entries(fields).forEach(
            function ([key, value]) {

                addRow(summaryTable, [

                    key,

                    value

                ]);

            }
        );


        // Duplicate tags

        const duplicateTable = getElement(
            'duplicateTableBody'
        );

        duplicateTable.replaceChildren();

        const duplicates = data.duplicate_tags || [];

        duplicates.forEach(function (tag) {

            addRow(duplicateTable, [

                tag.name,

                tag.count

            ]);

        });

        if (duplicates.length === 0) {

            emptyTable(

                duplicateTable,

                2,

                'No duplicate tags detected'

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

                'No issues detected in basic checks'

            );

        }


        // Recommendations

        const recommendationList = getElement(
            'recommendationList'
        );

        recommendationList.replaceChildren();

        const recommendations =
            data.recommendations || [];

        recommendations.forEach(
            function (recommendation) {

                const li = document.createElement('li');

                li.textContent = recommendation;

                recommendationList.appendChild(li);

            }
        );

        if (recommendations.length === 0) {

            const li = document.createElement('li');

            li.textContent =
                'No additional recommendations.';

            recommendationList.appendChild(li);

        }


        // Display result

        metaResult.style.display = 'block';


    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);


    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Check Meta Tags';

    }

});