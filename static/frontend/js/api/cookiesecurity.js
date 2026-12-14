const form = document.getElementById('cookieForm');

form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById('websiteUrl').value.trim();

    const loading = document.getElementById('loading');
    const errorMessage = document.getElementById('errorMessage');
    const cookieResult = document.getElementById('cookieResult');
    const submitBtn = document.getElementById('submitBtn');

    const cookieStatus = document.getElementById('cookieStatus');
    const summaryTable = document.getElementById('summaryTableBody');
    const cookieTable = document.getElementById('cookieTableBody');
    const scanWarnings = document.getElementById('scanWarnings');

    // Reset previous result

    loading.style.display = 'block';
    errorMessage.style.display = 'none';
    cookieResult.style.display = 'none';
    scanWarnings.style.display = 'none';

    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    summaryTable.replaceChildren();
    cookieTable.replaceChildren();

    try {

        // Call API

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
                result.message || 'Cookie security check failed';

            errorMessage.style.display = 'block';

            return;
        }

        const data = result.data;

        // Display summary

        document.getElementById('analyzedUrl').textContent =
            data.final_url;

        document.getElementById('totalCookies').textContent =
            data.total_cookies;

        document.getElementById('passedCookies').textContent =
            data.passed_cookies;

        document.getElementById('warningCookies').textContent =
            data.warning_cookies;

        document.getElementById('securityScore').textContent =
            data.security_score == null
                ? 'N/A'
                : data.security_score + '%';

        // Display status

        cookieStatus.textContent = data.status;

        if (!data.completed) {

            cookieStatus.className = 'alert alert-warning';

        } else if (data.total_cookies === 0) {

            cookieStatus.className = 'alert alert-info';

        } else if (data.warning_cookies === 0) {

            cookieStatus.className = 'alert alert-success';

        } else {

            cookieStatus.className = 'alert alert-warning';

        }

        // Display scan warnings

        if (data.warnings?.length > 0) {

            scanWarnings.textContent =
                data.warnings.join(' | ');

            scanWarnings.style.display = 'block';

        }

        // Summary table

        const fields = {

            'Original URL': data.original_url,

            'Final URL': data.final_url,

            'HTTP Status Code': data.status_code,

            'Total Cookies': data.total_cookies,

            'Secure Cookies': data.secure_cookies,

            'HttpOnly Cookies': data.http_only_cookies,

            'SameSite Cookies': data.same_site_cookies,

            'Passed Cookies': data.passed_cookies,

            'Cookies Needing Review': data.warning_cookies,

            'Total Redirects': data.redirect_count,

            'Check Completed':
                data.completed ? 'Yes' : 'No',

            'Basic Security Score':
                data.security_score == null
                    ? 'N/A'
                    : data.security_score + '%',

            'Status': data.status

        };

        Object.entries(fields).forEach(function ([key, value]) {

            const row = summaryTable.insertRow();

            row.insertCell().textContent = key;

            const valueCell = row.insertCell();

            valueCell.textContent = value ?? 'N/A';

            valueCell.style.overflowWrap = 'anywhere';

        });

        // Cookie details table

        data.cookies.forEach(function (cookie) {

            const row = cookieTable.insertRow();

            row.insertCell().textContent = cookie.name;
            const cookieValueCell = row.insertCell();

            cookieValueCell.textContent = cookie.value ?? 'N/A';

            cookieValueCell.style.wordBreak = 'break-all';

            cookieValueCell.style.minWidth = '200px';

            // Secure

            const secureCell = row.insertCell();

            secureCell.textContent =
                cookie.secure ? 'Yes' : 'No';

            secureCell.className =
                cookie.secure ? 'text-success' : 'text-danger';

            // HttpOnly

            const httpOnlyCell = row.insertCell();

            httpOnlyCell.textContent =
                cookie.http_only ? 'Yes' : 'No';

            httpOnlyCell.className =
                cookie.http_only ? 'text-success' : 'text-warning';

            // SameSite

            const sameSiteCell = row.insertCell();

            sameSiteCell.textContent = cookie.same_site;

            sameSiteCell.className =
                cookie.same_site === 'Not Set'
                    ? 'text-warning'
                    : '';

            // Other cookie information

            row.insertCell().textContent =
                cookie.domain ?? 'Host Only';

            row.insertCell().textContent =
                cookie.path ?? 'Default';

            row.insertCell().textContent =
                cookie.cookie_type;

            row.insertCell().textContent =
                cookie.expires ?? 'N/A';

            row.insertCell().textContent =
                cookie.max_age ?? 'N/A';

            row.insertCell().textContent =
                cookie.security_score + '%';

            // Cookie issues

            const issueCell = row.insertCell();

            issueCell.textContent =
                cookie.issues.length > 0
                    ? cookie.issues.join(' | ')
                    : 'No Issues Found';

            issueCell.className =
                cookie.issues.length > 0
                    ? 'text-warning'
                    : 'text-success';

            // Cookie status

            const statusCell = row.insertCell();

            statusCell.textContent = cookie.status;

            statusCell.className =
                cookie.status === 'Passed'
                    ? 'text-success'
                    : 'text-warning';

        });

        // No cookies found

        if (data.cookies.length === 0) {

            const row = cookieTable.insertRow();

            const cell = row.insertCell();

            cell.colSpan = 13;

            cell.textContent =
                'No Set-Cookie headers found in the website response.';

            cell.style.textAlign = 'center';

        }

        cookieResult.style.display = 'block';

    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);

    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Check Cookie Security';

    }

});