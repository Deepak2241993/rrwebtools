const form = document.getElementById('wordpressForm');


// Common function for table rows
function addRow(table, values) {

    const row = table.insertRow();

    values.forEach(function (value) {

        const cell = row.insertCell();

        cell.textContent = value ?? 'N/A';

        cell.style.overflowWrap = 'anywhere';

    });

    return row;

}


// Form submission
form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById(
        'websiteUrl'
    ).value.trim();

    const loading = document.getElementById('loading');

    const errorMessage = document.getElementById(
        'errorMessage'
    );

    const wordpressResult = document.getElementById(
        'wordpressResult'
    );

    const submitBtn = document.getElementById(
        'submitBtn'
    );

    const wordpressStatus = document.getElementById(
        'wordpressStatus'
    );

    const summaryTable = document.getElementById(
        'summaryTableBody'
    );

    const checksTable = document.getElementById(
        'checksTableBody'
    );

    const endpointTable = document.getElementById(
        'endpointTableBody'
    );

    const headerTable = document.getElementById(
        'headerTableBody'
    );

    const cookieTable = document.getElementById(
        'cookieTableBody'
    );

    const recommendationList = document.getElementById(
        'recommendationList'
    );

    // Reset previous result

    loading.style.display = 'block';

    errorMessage.style.display = 'none';

    wordpressResult.style.display = 'none';

    submitBtn.disabled = true;

    submitBtn.textContent = 'Checking...';

    summaryTable.replaceChildren();

    checksTable.replaceChildren();

    endpointTable.replaceChildren();

    headerTable.replaceChildren();

    cookieTable.replaceChildren();

    recommendationList.replaceChildren();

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
                result.message || 'Security check failed';

            errorMessage.style.display = 'block';

            return;

        }

        const data = result.data;

        // Display basic information

        document.getElementById(
            'analyzedUrl'
        ).textContent = data.final_url;

        document.getElementById(
            'wordpressDetected'
        ).textContent = data.wordpress_detected
            ? 'Yes'
            : 'Not Confirmed';

        document.getElementById(
            'wordpressVersion'
        ).textContent = data.wordpress_version
            ?? 'Not Detected';

        document.getElementById(
            'securityScore'
        ).textContent = data.security_score == null
            ? 'N/A'
            : data.security_score + '%';

        document.getElementById(
            'passedChecks'
        ).textContent = data.passed_checks;

        document.getElementById(
            'warningChecks'
        ).textContent = data.warning_checks;

        // Overall status

        wordpressStatus.textContent = data.status;

        if (!data.wordpress_detected) {

            wordpressStatus.className =
                'alert alert-info';

        } else if (data.warning_checks > 0) {

            wordpressStatus.className =
                'alert alert-warning';

        } else {

            wordpressStatus.className =
                'alert alert-success';

        }

        // Summary table

        const fields = {

            'Original URL': data.original_url,

            'Final URL': data.final_url,

            'HTTP Status': data.status_code,

            'WordPress Detected':
                data.wordpress_detected
                    ? 'Yes'
                    : 'Not Confirmed',

            'WordPress Version':
                data.wordpress_version
                ?? 'Not Detected',

            'Generator':
                data.generator ?? 'Not Detected',

            'HTTPS Enabled':
                data.https_enabled ? 'Yes' : 'No',

            'Total Checks': data.total_checks,

            'Passed Checks': data.passed_checks,

            'Warning Checks': data.warning_checks,

            'Unknown Checks': data.unknown_checks,

            'Detection Evidence':
                data.detection_evidence.join(' | ')
                || 'None',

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

        // Security checks

        data.checks.forEach(function (check) {

            const row = addRow(checksTable, [

                check.name,

                check.status,

                check.message

            ]);

            row.cells[1].className =
                check.status === 'Passed'
                    ? 'text-success'
                    : check.status === 'Warning'
                        ? 'text-warning'
                        : 'text-secondary';

        });

        // WordPress endpoints

        const endpointNames = {

            xmlrpc: 'XML-RPC',

            rest_api: 'REST API',

            readme: 'Readme File',

            directory_listing: 'Directory Listing'

        };

        Object.entries(data.endpoints).forEach(
            function ([key, endpoint]) {

                addRow(endpointTable, [

                    endpointNames[key] || key,

                    endpoint.url,

                    endpoint.status_code,

                    endpoint.status

                ]);

            }
        );

        if (Object.keys(data.endpoints).length === 0) {

            const row = endpointTable.insertRow();

            const cell = row.insertCell();

            cell.colSpan = 4;

            cell.textContent =
                'WordPress-specific checks were not performed.';

        }

        // Present security headers

        data.security_headers.present.forEach(
            function (header) {

                const row = addRow(headerTable, [

                    header.name,

                    header.value,

                    'Present'

                ]);

                row.cells[2].className = 'text-success';

            }
        );

        // Missing security headers

        data.security_headers.missing.forEach(
            function (header) {

                const row = addRow(headerTable, [

                    header,

                    'Not Set',

                    'Missing'

                ]);

                row.cells[2].className = 'text-warning';

            }
        );

        // Cookie security

        data.cookies.forEach(function (cookie) {

            addRow(cookieTable, [

                cookie.name,

                cookie.secure ? 'Yes' : 'No',

                cookie.http_only ? 'Yes' : 'No',

                cookie.same_site

            ]);

        });

        if (data.cookies.length === 0) {

            const row = cookieTable.insertRow();

            const cell = row.insertCell();

            cell.colSpan = 4;

            cell.textContent =
                'No Set-Cookie headers found.';

        }

        // Security recommendations

        data.recommendations.forEach(
            function (recommendation) {

                const li = document.createElement('li');

                li.textContent = recommendation;

                li.style.marginBottom = '10px';

                recommendationList.appendChild(li);

            }
        );

        wordpressResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent =
            'Check WordPress Security';

    }

});