const form = document.getElementById('dnsForm');

form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById('websiteUrl').value.trim();

    const loading = document.getElementById('loading');
    const errorMessage = document.getElementById('errorMessage');
    const dnsResult = document.getElementById('dnsResult');
    const submitBtn = document.getElementById('submitBtn');
    const tableBody = document.getElementById('dnsTableBody');

    // Reset previous result

    loading.style.display = 'block';
    errorMessage.style.display = 'none';
    dnsResult.style.display = 'none';

    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    tableBody.replaceChildren();

    try {

        // Call DNS Lookup API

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
                result.message || 'DNS lookup failed';

            errorMessage.style.display = 'block';

            return;
        }

        const data = result.data;

        // Display Summary

        document.getElementById('analyzedDomain').textContent =
            data.domain;

        document.getElementById('checkedTypes').textContent =
            data.checked_types;

        document.getElementById('totalRecords').textContent =
            data.total_records;

        document.getElementById('foundTypes').textContent =
            data.found_types;

        document.getElementById('missingCount').textContent =
            data.missing_count;

        document.getElementById('failedCount').textContent =
            data.failed_count;

        // Display Available DNS Records

        data.records.forEach(function (record) {

            const row = tableBody.insertRow();

            row.insertCell().textContent = record.type;

            const statusCell = row.insertCell();

            statusCell.textContent = 'Found';
            statusCell.className = 'text-success';

            const valueCell = row.insertCell();

            valueCell.textContent = record.value;
            valueCell.style.overflowWrap = 'anywhere';

            row.insertCell().textContent =
                record.ttl + ' seconds';

        });

        // Display Missing DNS Records

        data.missing.forEach(function (record) {

            const row = tableBody.insertRow();

            row.insertCell().textContent = record;

            const statusCell = row.insertCell();

            statusCell.textContent = 'Not Found';
            statusCell.className = 'text-warning';

            row.insertCell().textContent = '--';

            row.insertCell().textContent = '--';

        });

        // Display Failed Queries

        data.failed.forEach(function (record) {

            const row = tableBody.insertRow();

            row.insertCell().textContent = record.type;

            const statusCell = row.insertCell();

            statusCell.textContent = 'Failed';
            statusCell.className = 'text-danger';

            row.insertCell().textContent = record.message;

            row.insertCell().textContent = '--';

        });

        // Show Result

        dnsResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Check DNS Records';

    }

});