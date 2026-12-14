const form = document.getElementById('redirectForm');

form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById('websiteUrl').value.trim();

    const loading = document.getElementById('loading');
    const errorMessage = document.getElementById('errorMessage');
    const redirectResult = document.getElementById('redirectResult');
    const submitBtn = document.getElementById('submitBtn');

    const redirectStatus = document.getElementById('redirectStatus');
    const summaryTable = document.getElementById('summaryTableBody');
    const redirectTable = document.getElementById('redirectTableBody');

    // Reset previous result

    loading.style.display = 'block';
    errorMessage.style.display = 'none';
    redirectResult.style.display = 'none';

    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    summaryTable.replaceChildren();
    redirectTable.replaceChildren();

    try {

        // Call HTTPS Redirect API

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

        // Validate API response

        if (!response.ok || !result.status) {

            errorMessage.textContent =
                result.message || 'HTTPS redirect check failed';

            errorMessage.style.display = 'block';

            return;
        }

        const data = result.data;

        // Display Summary

        document.getElementById('redirectCount').textContent =
            data.redirect_count;

        document.getElementById('responseTime').textContent =
            data.response_time_ms + ' ms';

        // Display Status

        redirectStatus.textContent = data.status;

        if (
            data.redirect_loop ||
            data.redirect_limit_exceeded ||
            data.https_downgrade ||
            !data.completed
        ) {

            redirectStatus.className = 'alert alert-danger';

        } else if (data.https_redirect) {

            redirectStatus.className = 'alert alert-success';

        } else {

            redirectStatus.className = 'alert alert-warning';

        }

        // Summary Information

        const fields = {

            'Original URL': data.original_url,

            'Final URL': data.final_url,

            'HTTPS Redirect':
                data.https_redirect ? 'Enabled' : 'Not Enabled',

            'Total Redirects': data.redirect_count,

            'Final Status Code': data.final_status_code,

            'Redirect Loop':
                data.redirect_loop ? 'Detected' : 'Not Detected',

            'Redirect Limit Exceeded':
                data.redirect_limit_exceeded ? 'Yes' : 'No',

            'HTTPS Downgrade':
                data.https_downgrade ? 'Detected' : 'Not Detected',

            'Check Completed':
                data.completed ? 'Yes' : 'No',

            'Response Time': data.response_time_ms + ' ms',

            'Status': data.status

        };

        // Generate Summary Table

        Object.entries(fields).forEach(function ([key, value]) {

            const row = summaryTable.insertRow();

            row.insertCell().textContent = key;

            const valueCell = row.insertCell();

            valueCell.textContent = value ?? 'N/A';

            valueCell.style.overflowWrap = 'anywhere';

            if (
                value === 'Enabled' ||
                value === 'Not Detected'
            ) {

                valueCell.className = 'text-success';

            } else if (
                value === 'Detected' ||
                value === 'Not Enabled'
            ) {

                valueCell.className = 'text-danger';

            }

        });

        // Generate Redirect Chain Table

        data.redirect_chain.forEach(function (item, index) {

            const row = redirectTable.insertRow();

            row.insertCell().textContent = index + 1;

            const urlCell = row.insertCell();

            urlCell.textContent = item.url;

            urlCell.style.overflowWrap = 'anywhere';

            const statusCell = row.insertCell();

            statusCell.textContent = item.status_code;

            if (
                item.status_code >= 200 &&
                item.status_code < 300
            ) {

                statusCell.className = 'text-success';

            } else if (
                item.status_code >= 300 &&
                item.status_code < 400
            ) {

                statusCell.className = 'text-warning';

            } else if (item.status_code >= 400) {

                statusCell.className = 'text-danger';

            }

            const locationCell = row.insertCell();

            locationCell.textContent = item.location || '--';

            locationCell.style.overflowWrap = 'anywhere';

            row.insertCell().textContent =
                item.response_time_ms + ' ms';

        });

        // Show Result

        redirectResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Check HTTPS Redirect';

    }

});