const form = document.getElementById('sslForm');

form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById('websiteUrl').value.trim();

    const loading = document.getElementById('loading');
    const errorMessage = document.getElementById('errorMessage');
    const sslResult = document.getElementById('sslResult');
    const submitBtn = document.getElementById('submitBtn');
    const tableBody = document.getElementById('sslTableBody');
    const sslStatus = document.getElementById('sslStatus');

    // Reset previous result

    loading.style.display = 'block';
    errorMessage.style.display = 'none';
    sslResult.style.display = 'none';

    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    tableBody.replaceChildren();

    try {

        // Call SSL API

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

        // Check API response

        if (!response.ok || !result.status) {

            errorMessage.textContent =
                result.message || 'SSL check failed';

            errorMessage.style.display = 'block';

            return;
        }

        const data = result.data;

        // Display Domain

        document.getElementById('analyzedDomain').textContent =
            data.domain;

        document.getElementById('remainingDays').textContent =
            data.remaining_days ?? 'N/A';

        // Display SSL Status

        sslStatus.textContent = 'SSL Status: ' + data.status;

        if (!data.ssl_valid) {

            sslStatus.className = 'alert alert-danger';

        } else if (data.status === 'Expiring Soon') {

            sslStatus.className = 'alert alert-warning';

        } else {

            sslStatus.className = 'alert alert-success';

        }

        // Certificate Information

        const fields = {

            'Domain': data.domain,

            'SSL Available': data.ssl_available ? 'Yes' : 'No',

            'SSL Valid': data.ssl_valid ? 'Yes' : 'No',

            'Hostname Verified':
                data.hostname_verified == null
                    ? 'Not Verified'
                    : data.hostname_verified ? 'Yes' : 'No',

            'Issued To': data.issued_to,

            'Issued By': data.issued_by,

            'Organization': data.organization,

            'Issuer Country': data.country,

            'Issued Date': formatDate(data.issued_date),

            'Expiry Date': formatDate(data.expiry_date),

            'Remaining Days': data.remaining_days,

            'TLS Version': data.tls_version,

            'Serial Number': data.serial_number,

            'Alternative Names':
                data.alternative_names?.join(', '),

            'Certificate Status': data.status,

            'Message': data.message

        };

        // Generate Table Rows

        Object.entries(fields).forEach(function ([key, value]) {

            if (value === undefined || value === null) {
                return;
            }

            const row = tableBody.insertRow();

            row.insertCell().textContent = key;

            const valueCell = row.insertCell();

            valueCell.textContent = value;

            if (value === 'Yes' || value === 'Valid') {

                valueCell.className = 'text-success';

            } else if (value === 'No' || value === 'Invalid') {

                valueCell.className = 'text-danger';

            } else if (value === 'Expiring Soon') {

                valueCell.className = 'text-warning';

            }

        });

        // Show Result

        sslResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;
        submitBtn.textContent = 'Check SSL Certificate';

    }

});


// Format Certificate Date

function formatDate(date) {

    if (!date) {
        return 'N/A';
    }

    return new Date(date).toLocaleString('en-IN', {

        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: true,
        timeZone: 'Asia/Kolkata',
        timeZoneName: 'short'

    });

}