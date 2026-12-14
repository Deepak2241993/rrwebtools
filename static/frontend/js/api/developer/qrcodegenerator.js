(() => {

    const el = id => document.getElementById(id);

    const tool = el("qrTool");

    const API_URL = tool.dataset.api;

    const MAX_DATA_SIZE = 2000;

    let activeType = "url";

    let generatedQr = null;

    let busy = false;

    let previewTimer = null;


    // Common Functions

    function value(id) {

        return el(id).value;

    }


    function showMessage(message, success = true) {

        const box = el("qrMessage");

        box.textContent = message;

        box.className = success

            ? "qr-success"

            : "qr-error";

        box.hidden = false;

    }


    function resetResult() {

        generatedQr = null;

        el("qrImage").removeAttribute("src");

        el("qrImage").hidden = true;

        el("qrPlaceholder").hidden = false;

        el("qrResult").hidden = true;

        el("qrMessage").hidden = true;

    }


    function setBusy(status) {

        busy = status;

        tool.querySelectorAll(

            "button, input, textarea, select"

        ).forEach(control => {

            control.disabled = status;

        });

    }


    // Tab Navigation

    const tabButtons = tool.querySelectorAll(
        ".qr-tab-btn"
    );

    const tabContents = tool.querySelectorAll(
        ".qr-type-content"
    );


    function openTab(type) {

        clearTimeout(previewTimer);

        activeType = type;

        tabButtons.forEach(button => {

            button.classList.toggle(

                "active",

                button.dataset.type === type

            );

        });

        tabContents.forEach(content => {

            content.hidden = content.id !== `${type}Tab`;

        });

        resetResult();

    }


    tabButtons.forEach(button => {

        button.onclick = () => {

            openTab(button.dataset.type);

        };

    });


    // Validate Website URL

    function validateUrl(input) {

        let url;

        try {

            url = new URL(input.trim());

        } catch {

            throw new Error(
                "Enter a valid website URL."
            );

        }

        if (!["http:", "https:"].includes(url.protocol)) {

            throw new Error(
                "Only HTTP and HTTPS URLs are supported."
            );

        }

        if (url.username || url.password) {

            throw new Error(
                "URLs containing credentials are not supported."
            );

        }

        return url.href;

    }


    // Validate Phone Number

    function validatePhone(input) {

        const phone = input.trim().replace(
            /[\s()-]/g,
            ""
        );

        if (!/^\+?[1-9]\d{6,14}$/.test(phone)) {

            throw new Error(
                "Enter a valid phone number with country code."
            );

        }

        return phone;

    }


    // Validate Email

    function validateEmail(input) {

        const email = input.trim();

        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {

            throw new Error(
                "Enter a valid email address."
            );

        }

        return email;

    }


    // Escape Wi-Fi Special Characters

    function escapeWifi(input) {

        return input.replace(
            /[\\;,:"]/g,
            "\\$&"
        );

    }


    // Escape vCard Special Characters

    function escapeVcard(input) {

        return input

            .replace(/\\/g, "\\\\")

            .replace(/\r\n|\r|\n/g, "\\n")

            .replace(/;/g, "\\;")

            .replace(/,/g, "\\,");

    }


    // Prepare QR Code Data

    function getQrData() {

        switch (activeType) {

            case "url":

                return validateUrl(
                    value("websiteUrl")
                );


            case "text":

                if (!value("qrText").trim()) {

                    throw new Error(
                        "Please enter text."
                    );

                }

                return value("qrText");


            case "wifi": {

                const ssid = value("wifiName");

                const security = value("wifiSecurity");

                const password = value("wifiPassword");

                const hidden = el("wifiHidden").checked;

                if (!ssid.trim()) {

                    throw new Error(
                        "Enter Wi-Fi network name."
                    );

                }

                if (security !== "nopass" && !password) {

                    throw new Error(
                        "Enter Wi-Fi password."
                    );

                }

                const passwordField = security === "nopass"

                    ? ""

                    : `P:${escapeWifi(password)};`;

                return (

                    `WIFI:T:${security};`

                    + `S:${escapeWifi(ssid)};`

                    + passwordField

                    + `H:${hidden ? "true" : "false"};;`

                );

            }


            case "email": {

                const email = validateEmail(
                    value("emailAddress")
                );

                const subject = encodeURIComponent(
                    value("emailSubject")
                );

                const message = encodeURIComponent(
                    value("emailMessage")
                );

                const address = encodeURIComponent(email)

                    .replace(/%40/g, "@");

                return (

                    `mailto:${address}`

                    + `?subject=${subject}`

                    + `&body=${message}`

                );

            }


            case "phone":

                return `tel:${validatePhone(
                    value("phoneNumber")
                )}`;


            case "sms": {

                const phone = validatePhone(
                    value("smsNumber")
                );

                const message = encodeURIComponent(
                    value("smsMessage")
                );

                return `sms:${phone}?body=${message}`;

            }


            case "whatsapp": {

                const phone = validatePhone(

                    value("whatsappNumber")

                ).replace(/^\+/, "");

                const message = encodeURIComponent(

                    value("whatsappMessage")

                );

                return `https://wa.me/${phone}?text=${message}`;

            }


            case "vcard": {

                const name = value("contactName").trim();

                if (!name) {

                    throw new Error(
                        "Enter contact name."
                    );

                }

                const parts = [

                    "BEGIN:VCARD",

                    "VERSION:3.0",

                    `FN:${escapeVcard(name)}`,

                    `N:;${escapeVcard(name)};;;`

                ];

                if (value("contactCompany").trim()) {

                    parts.push(

                        `ORG:${escapeVcard(value("contactCompany"))}`

                    );

                }

                if (value("contactDesignation").trim()) {

                    parts.push(

                        `TITLE:${escapeVcard(value("contactDesignation"))}`

                    );

                }

                if (value("contactPhone").trim()) {

                    parts.push(

                        `TEL;TYPE=CELL:${validatePhone(value("contactPhone"))}`

                    );

                }

                if (value("contactEmail").trim()) {

                    parts.push(

                        `EMAIL:${escapeVcard(validateEmail(value("contactEmail")))}`

                    );

                }

                if (value("contactWebsite").trim()) {

                    parts.push(

                        `URL:${validateUrl(value("contactWebsite"))}`

                    );

                }

                if (value("contactAddress").trim()) {

                    parts.push(

                        `ADR;TYPE=WORK:;;${escapeVcard(value("contactAddress"))};;;;`

                    );

                }

                parts.push("END:VCARD");

                return parts.join("\r\n") + "\r\n";

            }


            default:

                throw new Error(
                    "Invalid QR Code type."
                );

        }

    }


    // QR Code Settings

    function getSettings() {

        const settings = {

            data: getQrData(),

            size: Number(value("qrSize")),

            foreground: value("foregroundColor"),

            background: value("backgroundColor"),

            error_correction: value("errorCorrection"),

            margin: Number(value("qrMargin"))

        };

        const dataSize = new TextEncoder().encode(

            settings.data

        ).length;

        if (dataSize > MAX_DATA_SIZE) {

            throw new Error(
                "Maximum QR Code data size is 2000 bytes."
            );

        }

        if (![256, 512, 1024, 2048].includes(settings.size)) {

            throw new Error("Invalid image size.");

        }

        if (
            !/^#[0-9a-f]{6}$/i.test(settings.foreground)
            || !/^#[0-9a-f]{6}$/i.test(settings.background)
        ) {

            throw new Error("Invalid QR Code color.");

        }

        if (
            settings.foreground.toLowerCase()
            === settings.background.toLowerCase()
        ) {

            throw new Error(
                "Foreground and background colors must be different."
            );

        }

        if (
            !Number.isInteger(settings.margin)
            || settings.margin < 4
            || settings.margin > 10
        ) {

            throw new Error("Invalid QR Code margin.");

        }

        if (!["L", "M", "Q", "H"].includes(settings.error_correction)) {

            throw new Error("Invalid error correction level.");

        }

        return settings;

    }


    // Browser QR Code Generation

    function generateBrowserQr(settings) {

        if (typeof qrcode !== "function") {

            throw new Error(
                "QR Code JavaScript library is not loaded."
            );

        }

        // UTF-8 support

        qrcode.stringToBytes = text =>

            Array.from(new TextEncoder().encode(text));


        // Automatically select QR Code version

        const qr = qrcode(

            0,

            settings.error_correction

        );

        qr.addData(settings.data, "Byte");

        try {

            qr.make();

        } catch {

            throw new Error(
                "Data is too large for the selected QR Code settings."
            );

        }

        const modules = qr.getModuleCount();

        const totalModules = modules + settings.margin * 2;

        const scale = Math.floor(

            settings.size / totalModules

        );

        if (scale < 1) {

            throw new Error(
                "Select a larger QR Code image size."
            );

        }

        const offset = Math.floor(

            (settings.size - totalModules * scale) / 2

        ) + settings.margin * scale;


        // Generate PNG using Canvas

        const canvas = document.createElement("canvas");

        canvas.width = settings.size;

        canvas.height = settings.size;

        const context = canvas.getContext("2d");

        context.fillStyle = settings.background;

        context.fillRect(

            0,

            0,

            settings.size,

            settings.size

        );

        context.fillStyle = settings.foreground;

        const svgPaths = [];

        for (let row = 0; row < modules; row++) {

            for (let col = 0; col < modules; col++) {

                if (qr.isDark(row, col)) {

                    const x = offset + col * scale;

                    const y = offset + row * scale;

                    context.fillRect(

                        x,

                        y,

                        scale,

                        scale

                    );

                    svgPaths.push(

                        `M${x} ${y}h${scale}v${scale}h-${scale}z`

                    );

                }

            }

        }


        // Generate SVG

        const svg = `

            <svg xmlns="http://www.w3.org/2000/svg"

                 width="${settings.size}"

                 height="${settings.size}"

                 viewBox="0 0 ${settings.size} ${settings.size}"

                 shape-rendering="crispEdges">

                <rect width="100%"
                      height="100%"
                      fill="${settings.background}"/>

                <path d="${svgPaths.join("")}"
                      fill="${settings.foreground}"/>

            </svg>

        `.trim();

        const png = canvas.toDataURL("image/png");

        return {

            png,

            svg,

            width: settings.size,

            height: settings.size,

            version: (modules - 17) / 4,

            modules,

            data_size: new TextEncoder().encode(

                settings.data

            ).length

        };

    }


    // Python API QR Code Generation

    async function generateApiQr(settings) {

        const response = await fetch(API_URL, {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            cache: "no-store",

            body: JSON.stringify(settings)

        });

        const contentType =

            response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {

            throw new Error(

                `Server error: HTTP ${response.status}`

            );

        }

        const result = await response.json();

        if (!response.ok || !result.status) {

            throw new Error(

                result.message || "QR Code generation failed."

            );

        }

        return result.data;

    }


    // Render QR Code

    function renderQr(result) {

        generatedQr = result;

        el("qrImage").src = result.png;

        el("qrImage").hidden = false;

        el("qrPlaceholder").hidden = true;

        el("qrResult").hidden = false;

        el("qrDimensions").textContent =

            `${result.width} × ${result.height}`;

        el("qrVersion").textContent = result.version;

        el("qrModules").textContent =

            `${result.modules} × ${result.modules}`;

        el("qrDataSize").textContent =

            `${result.data_size} B`;

    }


    // Generate QR Code

    async function generateQr(automatic = false) {

        if (busy) return;

        clearTimeout(previewTimer);

        resetResult();

        setBusy(true);

        try {

            const settings = getSettings();

            let result;

            if (value("processingMode") === "browser") {

                result = generateBrowserQr(settings);

            } else {

                result = await generateApiQr(settings);

            }

            renderQr(result);

            if (!automatic) {

                showMessage(
                    "QR Code generated successfully."
                );

            }

        } catch (error) {

            if (!automatic) {

                showMessage(error.message, false);

            }

        } finally {

            setBusy(false);

        }

    }


    el("generateQrBtn").onclick = () => generateQr();


    // Live Preview in Browser Mode

    function schedulePreview() {

        clearTimeout(previewTimer);

        resetResult();

        if (value("processingMode") !== "browser") {

            return;

        }

        previewTimer = setTimeout(() => {

            generateQr(true);

        }, 400);

    }


    tool.querySelectorAll(

        ".qr-type-content input, " +

        ".qr-type-content textarea, " +

        ".qr-type-content select, " +

        ".qr-settings input, " +

        ".qr-settings select"

    ).forEach(control => {

        if (control.id !== "processingMode") {

            control.addEventListener(

                "input",

                schedulePreview

            );

        }

    });


    // Processing Mode

    function updateMode() {

        clearTimeout(previewTimer);

        resetResult();

        el("qrPrivacy").textContent =

            value("processingMode") === "browser"

            ? "Private mode: QR Code data stays in your browser."

            : "API mode: QR Code data is sent to the server. Avoid sensitive information.";

    }


    el("processingMode").onchange = updateMode;


    // Wi-Fi Security

    el("wifiSecurity").onchange = () => {

        const openNetwork =

            value("wifiSecurity") === "nopass";

        el("wifiPasswordGroup").hidden = openNetwork;

        if (openNetwork) {

            el("wifiPassword").value = "";

        }

        schedulePreview();

    };


    // Show / Hide Wi-Fi Password

    el("showWifiPassword").onclick = () => {

        const input = el("wifiPassword");

        input.type = input.type === "password"

            ? "text"

            : "password";

        el("showWifiPassword").textContent =

            input.type === "password"

            ? "Show Password"

            : "Hide Password";

    };


    // Download PNG

    el("downloadPngBtn").onclick = () => {

        if (!generatedQr) return;

        const link = document.createElement("a");

        link.href = generatedQr.png;

        link.download = `qrcode-${activeType}.png`;

        link.click();

    };


    // Download SVG

    el("downloadSvgBtn").onclick = () => {

        if (!generatedQr) return;

        const blob = new Blob(

            [generatedQr.svg],

            { type: "image/svg+xml;charset=utf-8" }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = `qrcode-${activeType}.svg`;

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };


    // Copy QR Code Image

    el("copyQrBtn").onclick = async () => {

        if (!generatedQr) return;

        try {

            const response = await fetch(generatedQr.png);

            const blob = await response.blob();

            await navigator.clipboard.write([

                new ClipboardItem({

                    "image/png": blob

                })

            ]);

            showMessage(
                "QR Code image copied successfully."
            );

        } catch {

            showMessage(

                "Image clipboard is unavailable. Download PNG instead.",

                false

            );

        }

    };


    // Sample Data

    el("sampleQrBtn").onclick = () => {

        switch (activeType) {

            case "url":

                el("websiteUrl").value =

                    "https://rrwebdevelopment.in/";

                break;


            case "text":

                el("qrText").value =

                    "Welcome to RR Web Development";

                break;


            case "wifi":

                el("wifiName").value = "Sample-WiFi";

                el("wifiSecurity").value = "WPA";

                el("wifiPasswordGroup").hidden = false;

                el("wifiPassword").value = "ExampleOnly123";

                break;


            case "email":

                el("emailAddress").value =

                    "demo@example.com";

                el("emailSubject").value =

                    "Website Development Inquiry";

                el("emailMessage").value =

                    "Hello, I need website development services.";

                break;


            case "phone":

                el("phoneNumber").value = "+12025550123";

                break;


            case "sms":

                el("smsNumber").value = "+12025550123";

                el("smsMessage").value = "Hello";

                break;


            case "whatsapp":

                el("whatsappNumber").value = "+12025550123";

                el("whatsappMessage").value =

                    "Hello, I need more information.";

                break;


            case "vcard":

                el("contactName").value = "Sample Developer";

                el("contactCompany").value = "RR Web Development";

                el("contactDesignation").value = "Web Developer";

                el("contactWebsite").value =

                    "https://rrwebdevelopment.in/";

                break;

        }

        schedulePreview();

    };


    // Clear Form

    el("clearQrBtn").onclick = () => {

        clearTimeout(previewTimer);

        const panel = el(`${activeType}Tab`);

        panel.querySelectorAll(

            "input, textarea"

        ).forEach(input => {

            if (input.type === "checkbox") {

                input.checked = false;

            } else {

                input.value = "";

            }

        });

        if (activeType === "wifi") {

            el("wifiSecurity").value = "WPA";

            el("wifiPasswordGroup").hidden = false;

            el("wifiPassword").type = "password";

            el("showWifiPassword").textContent = "Show Password";

        }

        resetResult();

    };


    updateMode();

    openTab("url");

})();