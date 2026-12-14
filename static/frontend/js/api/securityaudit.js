const form = document.getElementById('auditForm');


// Common table row function
function addRow(table, values) {

    const row = table.insertRow();

    values.forEach(function (value) {

        const cell = row.insertCell();

        cell.textContent = value ?? 'N/A';

        cell.style.overflowWrap = 'anywhere';

    });

    return row;
}


// Format field name
function formatFieldName(key) {

    return key
        .replace(/_/g, ' ')
        .replace(/\b\w/g, char => char.toUpperCase());

}


// Format severity color
function getSeverityClass(severity) {

    switch (severity) {

        case 'Critical':
        case 'High':
            return 'text-danger';

        case 'Medium':
            return 'text-warning';

        case 'Low':
        case 'Info':
            return 'text-info';

        default:
            return 'text-secondary';

    }
}


// Format nested API response
function formatDetails(data) {

    // Null values
    if (data === null || data === undefined) {

        return document.createTextNode('N/A');

    }

    // Boolean values
    if (typeof data === 'boolean') {

        const span = document.createElement('span');

        span.textContent = data ? 'Yes' : 'No';

        return span;

    }

    // Array values
    if (Array.isArray(data)) {

        const container = document.createElement('div');

        if (data.length === 0) {

            container.textContent = 'No Records Found';

            return container;

        }

        data.forEach(function (item, index) {

            const itemBox = document.createElement('div');

            itemBox.className = 'audit-detail-item';

            if (typeof item === 'object' && item !== null) {

                const heading = document.createElement('h5');

                heading.textContent =
                    item.name || 'Record ' + (index + 1);

                itemBox.appendChild(heading);

            }

            itemBox.appendChild(formatDetails(item));

            container.appendChild(itemBox);

        });

        return container;

    }

    // Object values
    if (typeof data === 'object') {

        const table = document.createElement('table');

        table.className = 'audit-detail-table';

        const entries = Object.entries(data);

        if (entries.length === 0) {

            return document.createTextNode('No Records Found');

        }

        entries.forEach(function ([key, value]) {

            const row = table.insertRow();

            const keyCell = row.insertCell();

            keyCell.textContent = formatFieldName(key);

            keyCell.className = 'audit-detail-key';

            const valueCell = row.insertCell();

            valueCell.appendChild(formatDetails(value));

        });

        return table;

    }

    // String and numeric values
    return document.createTextNode(String(data));

}


// Display expandable evidence
function addEvidence(cell, evidence) {

    if (evidence === null || evidence === undefined) {

        cell.textContent = 'N/A';

        return;

    }

    if (typeof evidence !== 'object') {

        cell.textContent = String(evidence);

        return;

    }

    const details = document.createElement('details');

    details.className = 'audit-details';

    const summary = document.createElement('summary');

    summary.textContent = 'View Details';

    summary.className = 'audit-details-btn';

    const content = document.createElement('div');

    content.className = 'audit-details-content';

    content.appendChild(formatDetails(evidence));

    details.addEventListener('toggle', function () {

        summary.textContent = details.open
            ? 'Hide Details'
            : 'View Details';

    });

    details.appendChild(summary);

    details.appendChild(content);

    cell.appendChild(details);

}


// Create full-width expandable service details
function addServiceDetails(table, row, service) {

    const buttonCell = row.insertCell();

    const button = document.createElement('button');

    button.type = 'button';

    button.className = 'audit-details-btn';

    button.textContent = 'View Details';

    button.setAttribute('aria-expanded', 'false');

    buttonCell.appendChild(button);

    // Create separate full-width details row
    const detailRow = table.insertRow();

    detailRow.className = 'audit-expanded-row';

    detailRow.style.display = 'none';

    const detailCell = detailRow.insertCell();

    detailCell.colSpan = 4;

    const content = document.createElement('div');

    content.className = 'audit-details-content';

    content.appendChild(

        formatDetails(
            service.status
                ? service.data
                : service.error
        )

    );

    detailCell.appendChild(content);

    // Toggle details
    button.addEventListener('click', function () {

        const isHidden = detailRow.style.display === 'none';

        detailRow.style.display = isHidden
            ? 'table-row'
            : 'none';

        button.textContent = isHidden
            ? 'Hide Details'
            : 'View Details';

        button.setAttribute(
            'aria-expanded',
            String(isHidden)
        );

    });

}


// Submit audit form
form.addEventListener('submit', async function (e) {

    e.preventDefault();

    const url = document.getElementById(
        'websiteUrl'
    ).value.trim();

    const loading = document.getElementById('loading');

    const errorMessage = document.getElementById(
        'errorMessage'
    );

    const auditResult = document.getElementById(
        'auditResult'
    );

    const submitBtn = document.getElementById(
        'submitBtn'
    );

    const auditStatus = document.getElementById(
        'auditStatus'
    );

    const summaryTable = document.getElementById(
        'summaryTableBody'
    );

    const serviceTable = document.getElementById(
        'serviceTableBody'
    );

    const findingTable = document.getElementById(
        'findingTableBody'
    );

    const recommendationList = document.getElementById(
        'recommendationList'
    );


    // Validate input
    if (!url) {

        errorMessage.textContent =
            'Please enter a website URL';

        errorMessage.style.display = 'block';

        return;

    }


    // Reset previous results
    loading.style.display = 'block';

    errorMessage.style.display = 'none';

    auditResult.style.display = 'none';

    submitBtn.disabled = true;

    submitBtn.textContent = 'Running Security Audit...';

    summaryTable.replaceChildren();

    serviceTable.replaceChildren();

    findingTable.replaceChildren();

    recommendationList.replaceChildren();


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


        // Check API response
        if (!response.ok || !result.status) {

            errorMessage.textContent =
                result.message || 'Security audit failed';

            errorMessage.style.display = 'block';

            return;

        }

        const data = result.data;


        // Basic information
        document.getElementById(
            'analyzedUrl'
        ).textContent = data.url;

        document.getElementById(
            'securityScore'
        ).textContent = data.security_score == null

            ? 'N/A - Incomplete Audit'

            : data.security_score + '%';


        // Risk level
        const riskLevel = document.getElementById(
            'riskLevel'
        );

        riskLevel.textContent = data.risk_level;

        riskLevel.className = getSeverityClass(
            data.risk_level
        );


        // Severity counts
        document.getElementById(
            'criticalCount'
        ).textContent = data.summary.critical;

        document.getElementById(
            'highCount'
        ).textContent = data.summary.high;

        document.getElementById(
            'mediumCount'
        ).textContent = data.summary.medium;

        document.getElementById(
            'lowCount'
        ).textContent = data.summary.low;

        document.getElementById(
            'infoCount'
        ).textContent = data.summary.info;


        // Overall audit status
        auditStatus.textContent = data.status;

        if (
            data.risk_level === 'Critical' ||
            data.risk_level === 'High'
        ) {

            auditStatus.className = 'alert alert-danger';

        } else if (!data.audit_complete) {

            auditStatus.className = 'alert alert-warning';

        } else if (data.security_score === 100) {

            auditStatus.className = 'alert alert-success';

        } else {

            auditStatus.className = 'alert alert-warning';

        }


        // Audit summary table
        const fields = {

            'Website URL': data.url,

            'Hostname': data.hostname,

            'Audit Date': new Date(
                data.audit_date
            ).toLocaleString('en-IN', {
                timeZone: 'Asia/Kolkata'
            }),

            'Security Score': data.security_score == null
                ? 'N/A'
                : data.security_score + '%',

            'Risk Level': data.risk_level,

            'Total Services': data.total_services,

            'Successful Services':
                data.successful_services,

            'Failed Services':
                data.failed_services,

            'Incomplete Services':
                (data.incomplete_services || []).join(', ')
                || 'None',

            'Total Findings': data.total_findings,

            'Audit Completed':
                data.audit_complete ? 'Yes' : 'Partial',

            'Execution Time':
                data.response_time_ms == null
                    ? 'N/A'
                    : (data.response_time_ms / 1000).toFixed(2)
                        + ' seconds',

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


        // Security service names
        const serviceNames = {

            security_headers: 'Security Headers',

            ssl_certificate: 'SSL Certificate',

            dns_lookup: 'DNS Lookup',

            domain_expiry: 'Domain Expiry',

            https_redirect: 'HTTPS Redirect',

            cookie_security: 'Cookie Security',

            wordpress_security: 'WordPress Security',

            mixed_content: 'Mixed Content',

            malware_check: 'Malware URL Checker'

        };


        // Display security services
        Object.entries(data.services || {}).forEach(
            function ([name, service]) {

                let serviceStatus = 'Failed';

                if (service.status) {

                    serviceStatus =
                        service.data?.completed === false
                            ? 'Partial'
                            : 'Completed';

                }

                const row = addRow(serviceTable, [

                    serviceNames[name] || formatFieldName(name),

                    serviceStatus,

                    service.response_time_ms != null

                        ? service.response_time_ms + ' ms'

                        : 'N/A'

                ]);

                // Service status color
                if (serviceStatus === 'Completed') {

                    row.cells[1].className = 'text-success';

                } else if (serviceStatus === 'Partial') {

                    row.cells[1].className = 'text-warning';

                } else {

                    row.cells[1].className = 'text-danger';

                }

                // Full-width expandable details
                addServiceDetails(
                    serviceTable,
                    row,
                    service
                );

            }
        );


        // Consolidated security findings
        const findings = data.findings || [];

        findings.forEach(function (finding, index) {

            const row = addRow(findingTable, [

                index + 1,

                finding.category,

                finding.title,

                finding.severity

            ]);

            row.cells[3].className =
                getSeverityClass(finding.severity);

            // Evidence
            const evidenceCell = row.insertCell();

            addEvidence(
                evidenceCell,
                finding.evidence
            );

            // Recommendation
            const recommendationCell = row.insertCell();

            recommendationCell.textContent =
                finding.recommendation ?? 'N/A';

        });


        // No findings
        if (findings.length === 0) {

            const row = findingTable.insertRow();

            const cell = row.insertCell();

            cell.colSpan = 6;

            cell.textContent = data.audit_complete

                ? 'No findings in completed basic checks.'

                : 'No findings reported by available checks.';

            cell.style.textAlign = 'center';

        }


        // Security recommendations
        const recommendations = data.recommendations || [];

        recommendations.forEach(function (recommendation) {

            const li = document.createElement('li');

            li.textContent = recommendation;

            li.className = 'audit-recommendation-item';

            recommendationList.appendChild(li);

        });


        // No recommendations
        if (recommendations.length === 0) {

            const li = document.createElement('li');

            li.textContent = data.audit_complete
                ? 'No additional recommendations from completed checks.'
                : 'Recommendations may be incomplete.';

            recommendationList.appendChild(li);

        }


        // Display final audit report
        auditResult.style.display = 'block';


    } catch (error) {

        errorMessage.textContent =
            'Something went wrong. Please try again.';

        errorMessage.style.display = 'block';

        console.error(error);


    } finally {

        loading.style.display = 'none';

        submitBtn.disabled = false;

        submitBtn.textContent = 'Run Security Audit';

    }

});