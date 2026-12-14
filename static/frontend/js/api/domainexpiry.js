const form = document.getElementById('domainForm');

form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById('websiteUrl').value.trim();

    const loading = document.getElementById('loading');
    const errorMessage = document.getElementById('errorMessage');
    const domainResult = document.getElementById('domainResult');
    const submitBtn = document.getElementById('submitBtn');
    const tableBody = document.getElementById('domainTableBody');
    const expiryStatus = document.getElementById('expiryStatus');

    // Reset previous result

    loading.style.display = 'block';
    errorMessage.style.display = 'none';
    domainResult.style.display = 'none';

    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    tableBody.replaceChildren();

    try {

        // Call Domain Expiry API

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

        // Validate response

        if (!response.ok || !result.status) {

            errorMessage.textContent =
                result.message || 'Domain check failed';

            errorMessage.style.display = 'block';

            return;
        }

        const data = result.data;

        // Display domain

        document.getElementById('analyzedDomain').textContent =
            data.domain;

        document.getElementById('remainingDays').textContent =
            data.remaining_days ?? 'N/A';

        document.getElementById('domainAge').textContent =
            formatDomainAge(data.domain_age_days);

        // Display expiry status

        expiryStatus.textContent =
            'Domain Expiry Status: ' + data.expiry_status;

        if (data.expiry_status === 'Expired') {

            expiryStatus.className = 'alert alert-danger';

        } else if (data.expiry_status === 'Expiring Soon') {

            expiryStatus.className = 'alert alert-warning';

        } else if (data.expiry_status === 'Active') {

            expiryStatus.className = 'alert alert-success';

        } else {

            expiryStatus.className = 'alert alert-info';

        }

        // Domain information

        const fields = {

            'Domain Name': data.domain,

            'Registrar': data.registrar,

            'Registration Date':
                formatDate(data.registration_date),

            'Expiry Date':
                formatDate(data.expiry_date),

            'Updated Date':
                formatDate(data.updated_date),

            'Remaining Days':
                data.remaining_days,

            'Domain Age':
                formatDomainAge(data.domain_age_days),

            'Domain Status':
                data.domain_status?.join(', '),

            'Name Servers':
                data.nameservers?.join(', '),

            'DNSSEC':
                data.dnssec == null
                    ? 'Unknown'
                    : data.dnssec ? 'Enabled' : 'Disabled',

            'Expiry Status':
                data.expiry_status,

            'RDAP Server':
                data.rdap_server

        };

        // Generate table rows

        Object.entries(fields).forEach(function ([key, value]) {

            const row = tableBody.insertRow();

            row.insertCell().textContent = key;

            const valueCell = row.insertCell();

            valueCell.textContent =
                value == null || value === '' ? 'N/A' : value;

            valueCell.style.overflowWrap = 'anywhere';

            if (value === 'Active') {

                valueCell.className = 'text-success';

            } else if (value === 'Expired') {

                valueCell.className = 'text-danger';

            } else if (value === 'Expiring Soon') {

                valueCell.className = 'text-warning';

            }

        });

        // Show result

        domainResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Check Domain Expiry';

    }

});


// Format date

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
        hour12: true,
        timeZone: 'Asia/Kolkata',
        timeZoneName: 'short'

    });

}


// Format approximate domain age

function formatDomainAge(days) {

    if (days == null) {
        return 'N/A';
    }

    const years = Math.floor(days / 365);

    const months = Math.floor((days % 365) / 30);

    const remainingDays = (days % 365) % 30;

    return `${years} Years, ${months} Months, ${remainingDays} Days`;

}