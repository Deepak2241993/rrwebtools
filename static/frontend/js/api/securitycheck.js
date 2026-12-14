const form = document.getElementById('securityForm');

form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById('websiteUrl').value.trim();
    const loading = document.getElementById('loading');
    const errorMessage = document.getElementById('errorMessage');
    const securityResult = document.getElementById('securityResult');
    const submitBtn = document.getElementById('submitBtn');
    const tableBody = document.getElementById('headerTableBody');

    // Reset previous result
    loading.style.display = 'block';
    errorMessage.style.display = 'none';
    securityResult.style.display = 'none';

    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    tableBody.replaceChildren();

    try {

        // Call Security Headers API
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

        // Check API response status
        if (!response.ok || !result.status) {

            errorMessage.textContent = result.message;
            errorMessage.style.display = 'block';

            return;
        }

        const data = result.data;

        // Display summary
        document.getElementById('analyzedUrl').textContent =
            data.url;

        document.getElementById('presentCount').textContent =
            data.present_count;

        document.getElementById('missingCount').textContent =
            data.missing_count;

        // Present Headers
        data.present.forEach(function (header) {

            const row = tableBody.insertRow();

            row.insertCell().textContent = header.name;

            const statusCell = row.insertCell();

            statusCell.textContent = 'Present';
            statusCell.className = 'text-success';

            row.insertCell().textContent = header.value;

        });

        // Missing Headers
        data.missing.forEach(function (header) {

            const row = tableBody.insertRow();

            row.insertCell().textContent = header;

            const statusCell = row.insertCell();

            statusCell.textContent = 'Missing';
            statusCell.className = 'text-danger';

            row.insertCell().textContent = '--';

        });

        // Show final result
        securityResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;
        submitBtn.textContent = 'Check Security';

    }

});