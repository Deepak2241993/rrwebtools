(() => {

    const el = id => document.getElementById(id);
    // Password Tool Tab Navigation

const tabButtons = document.querySelectorAll(
    "#passwordTool .password-tab-btn"
);

const tabContents = document.querySelectorAll(
    "#passwordTool .password-tab-content"
);


function openPasswordTab(tabId) {

    // Update all tab buttons

    tabButtons.forEach(button => {

        const isActive = button.dataset.tab === tabId;

        button.classList.toggle("active", isActive);

        button.setAttribute("aria-selected", isActive);

        button.tabIndex = isActive ? 0 : -1;

    });


    // Show selected tab content

    tabContents.forEach(content => {

        const isActive = content.id === tabId;

        content.classList.toggle("active", isActive);

        content.hidden = !isActive;

    });

}


// Tab click event

tabButtons.forEach(button => {

    button.addEventListener("click", function () {

        openPasswordTab(this.dataset.tab);

    });

});


// Keyboard navigation

tabButtons.forEach((button, index) => {

    button.addEventListener("keydown", function (event) {

        let nextIndex;

        if (event.key === "ArrowRight") {

            nextIndex = (index + 1) % tabButtons.length;

        } else if (event.key === "ArrowLeft") {

            nextIndex = (
                index - 1 + tabButtons.length
            ) % tabButtons.length;

        } else {

            return;

        }

        event.preventDefault();

        tabButtons[nextIndex].click();

        tabButtons[nextIndex].focus();

    });

});


// Default active tab

openPasswordTab("generatorTab");

    const UPPERCASE = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

    const LOWERCASE = "abcdefghijklmnopqrstuvwxyz";

    const NUMBERS = "0123456789";

    const SYMBOLS = "!@#$%^&*()-_=+[]{}:;,.?";

    const COMMON_PASSWORDS = new Set([

        "password",
        "password123",
        "123456",
        "123456789",
        "12345678",
        "qwerty",
        "admin",
        "admin123",
        "welcome",
        "letmein",
        "iloveyou",
        "abc123",
        "qwerty123"

    ]);

    let generatedPasswords = [];


    // Cryptographically secure random number

    function secureRandom(max) {

        const array = new Uint32Array(1);

        const range = 4294967296;

        const limit = range - (range % max);

        do {

            crypto.getRandomValues(array);

        } while (array[0] >= limit);

        return array[0] % max;

    }


    function showMessage(message, success = true) {

        const box = el("generatorMessage");

        box.textContent = message;

        box.className = success

            ? "password-success"

            : "password-error";

        box.hidden = false;

    }


    // Get selected character groups

    function getCharacterGroups() {

        let groups = [];

        if (el("uppercase").checked) {

            groups.push(UPPERCASE);

        }

        if (el("lowercase").checked) {

            groups.push(LOWERCASE);

        }

        if (el("numbers").checked) {

            groups.push(NUMBERS);

        }

        if (el("symbols").checked) {

            groups.push(SYMBOLS);

        }

        if (el("excludeSimilar").checked) {

            groups = groups.map(group =>

                group.replace(/[Il1O0o]/g, "")

            );

        }

        return groups;

    }


    // Generate one secure password

    function generatePassword(length, groups) {

        const characters = groups.join("");

        let password;

        do {

            password = "";

            for (let i = 0; i < length; i++) {

                password += characters[

                    secureRandom(characters.length)

                ];

            }

        } while (

            !groups.every(group =>

                Array.from(password).some(

                    char => group.includes(char)

                )

            )

        );

        return password;

    }


    // Password strength calculation

    function checkStrength(password) {

        const length = Array.from(password).length;

        const uppercaseCount =

            (password.match(/[A-Z]/g) || []).length;

        const lowercaseCount =

            (password.match(/[a-z]/g) || []).length;

        const numberCount =

            (password.match(/[0-9]/g) || []).length;

        const symbolCount =

            (password.match(/[^a-zA-Z0-9\s]/gu) || []).length;

        const uppercase = uppercaseCount > 0;

        const lowercase = lowercaseCount > 0;

        const numbers = numberCount > 0;

        const symbols = symbolCount > 0;

        const repeated =

            /(.)\1{2,}/u.test(password);

        const sequence =

            /1234|2345|3456|abcd|qwerty|asdf/i.test(password);

        const common =

            COMMON_PASSWORDS.has(password.toLowerCase())

            || /^(password|admin|qwerty|welcome|letmein|iloveyou)[0-9!@#$]*$/i.test(password);

        let score = Math.min(length * 4, 72);

        score += [

            uppercase,
            lowercase,
            numbers,
            symbols

        ].filter(Boolean).length * 7;

        const suggestions = [];

        if (length < 15) {

            suggestions.push(
                "Use at least 15 characters."
            );

        }

        if (repeated) {

            score -= 15;

            suggestions.push(
                "Avoid repeated characters."
            );

        }

        if (sequence) {

            score -= 15;

            suggestions.push(
                "Avoid predictable sequences."
            );

        }

        if (common) {

            score = Math.min(score, 10);

            suggestions.push(
                "Avoid commonly used passwords."
            );

        }

        if (length < 8) {

            score = Math.min(score, 25);

        } else if (length < 15) {

            score = Math.min(score, 59);

        }

        score = Math.max(0, Math.min(score, 100));

        let strength;

        let color;

        if (!password) {

            score = 0;

            strength = "Enter Password";

            color = "#94a3b8";

        } else if (score < 30) {

            strength = "Very Weak";

            color = "#dc2626";

        } else if (score < 50) {

            strength = "Weak";

            color = "#ea580c";

        } else if (score < 70) {

            strength = "Fair";

            color = "#ca8a04";

        } else if (score < 85) {

            strength = "Strong";

            color = "#65a30d";

        } else {

            strength = "Very Strong";

            color = "#16a34a";

        }

        suggestions.push(
            "Use a unique password for every account."
        );

        suggestions.push(
            "Enable multi-factor authentication."
        );

        return {

            score,

            strength,

            color,

            length,

            uppercaseCount,

            lowercaseCount,

            numberCount,

            symbolCount,

            uppercase,

            lowercase,

            numbers,

            symbols,

            repeated,

            sequence,

            common,

            suggestions

        };

    }


    // Render generated passwords

    function renderPasswords() {

        const container = el("generatedPasswords");

        container.replaceChildren();

        generatedPasswords.forEach(password => {

            const row = document.createElement("div");

            row.className = "generated-password-row";

            const value = document.createElement("input");

            value.type = "text";

            value.readOnly = true;

            value.value = password;

            value.className = "generated-password-value";

            value.setAttribute(
                "aria-label",
                "Generated password"
            );

            const strength = checkStrength(password);

            const badge = document.createElement("span");

            badge.className = "password-strength-badge";

            badge.textContent = strength.strength;

            badge.style.color = strength.color;

            const copyBtn = document.createElement("button");

            copyBtn.type = "button";

            copyBtn.className = "password-secondary-btn";

            copyBtn.textContent = "Copy";

            copyBtn.onclick = () => copyPassword(password);

            const checkBtn = document.createElement("button");

            checkBtn.type = "button";

            checkBtn.className = "password-secondary-btn";

            checkBtn.textContent = "Check";

            checkBtn.onclick = () => {

    el("checkPassword").value = password;

    renderStrength();

    el("checkPassword").scrollIntoView({

        behavior: "smooth",

        block: "center"

    });

};

            row.append(

                value,

                badge,

                copyBtn,

                checkBtn

            );

            container.appendChild(row);

        });

    }


    // Generate multiple passwords

    el("generateBtn").onclick = () => {

        try {

            generatedPasswords = [];

            renderPasswords();

            const groups = getCharacterGroups();

            if (!groups.length) {

                throw new Error(
                    "Select at least one character type."
                );

            }

            const length = Number(
                el("passwordLength").value
            );

            const quantity = Number(
                el("passwordQuantity").value
            );

            if (
                !Number.isInteger(length)
                || length < 8
                || length > 128
            ) {

                throw new Error(
                    "Invalid password length."
                );

            }

            if (
                !Number.isInteger(quantity)
                || quantity < 1
                || quantity > 50
            ) {

                throw new Error(
                    "Invalid password quantity."
                );

            }

            for (let i = 0; i < quantity; i++) {

                generatedPasswords.push(

                    generatePassword(length, groups)

                );

            }

            renderPasswords();

            showMessage(
                `${quantity} password(s) generated successfully.`
            );

        } catch (error) {

            showMessage(error.message, false);

        }

    };


    // Password length slider

    el("passwordLength").oninput = () => {

        el("lengthValue").textContent =

            el("passwordLength").value;

    };


    // Copy password

    async function copyPassword(password) {

        try {

            await navigator.clipboard.writeText(password);

            showMessage("Password copied successfully.");

        } catch {

            showMessage(

                "Clipboard unavailable. Copy manually.",

                false

            );

        }

    }


    // Copy all passwords

    el("copyAllBtn").onclick = () => {

        if (!generatedPasswords.length) {

            showMessage(
                "Generate passwords first.",
                false
            );

            return;

        }

        copyPassword(

            generatedPasswords.join("\n")

        );

    };


    // Download passwords

    el("downloadBtn").onclick = () => {

        if (!generatedPasswords.length) {

            showMessage(
                "Generate passwords first.",
                false
            );

            return;

        }

        if (!confirm(
            "Passwords will be downloaded as an unencrypted text file. Continue?"
        )) {

            return;

        }

        const blob = new Blob(

            [generatedPasswords.join("\n")],

            { type: "text/plain;charset=utf-8" }

        );

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = "generated-passwords.txt";

        link.click();

        setTimeout(() => {

            URL.revokeObjectURL(url);

        }, 1000);

    };


    // Render individual requirement

    function renderRequirement(container, label, passed) {

        const item = document.createElement("div");

        item.className = passed

            ? "requirement-passed"

            : "requirement-failed";

        const icon = document.createElement("i");

        icon.className = passed

            ? "fa fa-check-circle"

            : "fa fa-times-circle";

        const text = document.createElement("span");

        text.textContent = label;

        item.append(icon, text);

        container.appendChild(item);

    }


    // Render password strength

    function renderStrength() {

        const password = el("checkPassword").value;

        const result = checkStrength(password);

        el("strengthLabel").textContent =

            result.strength;

        el("strengthLabel").style.color =

            result.color;

        el("strengthScore").textContent =

            `${result.score} / 100`;

        el("strengthBar").style.width =

            `${result.score}%`;

        el("strengthBar").style.background =

            result.color;

        el("passwordSize").textContent =

            result.length;

        el("uppercaseCount").textContent =

            result.uppercaseCount;

        el("lowercaseCount").textContent =

            result.lowercaseCount;

        el("numberCount").textContent =

            result.numberCount;

        el("symbolCount").textContent =

            result.symbolCount;

        const requirements = el("passwordRequirements");

        requirements.replaceChildren();

        renderRequirement(

            requirements,

            "At least 15 characters",

            result.length >= 15

        );

        renderRequirement(

            requirements,

            "Uppercase letters",

            result.uppercase

        );

        renderRequirement(

            requirements,

            "Lowercase letters",

            result.lowercase

        );

        renderRequirement(

            requirements,

            "Numbers",

            result.numbers

        );

        renderRequirement(

            requirements,

            "Special or non-ASCII characters",

            result.symbols

        );

        const analysis = el("securityAnalysis");

        analysis.replaceChildren();

        if (password) {

            renderRequirement(

                analysis,

                "No listed common password detected",

                !result.common

            );

            renderRequirement(

                analysis,

                "No repeated characters detected",

                !result.repeated

            );

            renderRequirement(

                analysis,

                "No listed predictable sequence detected",

                !result.sequence

            );

        }

        const suggestions = el("passwordSuggestions");

        suggestions.replaceChildren();

        result.suggestions.forEach(suggestion => {

            const li = document.createElement("li");

            li.textContent = suggestion;

            suggestions.appendChild(li);

        });

    }


    // Real-time password checking

    el("checkPassword").oninput = renderStrength;


    // Show or hide password

    el("togglePassword").onclick = () => {

        const input = el("checkPassword");

        input.type = input.type === "password"

            ? "text"

            : "password";

        el("togglePassword").textContent =

            input.type === "password"

                ? "Show"

                : "Hide";

    };


    // Clear everything

    el("clearBtn").onclick = () => {

        generatedPasswords = [];

        el("generatedPasswords").replaceChildren();

        el("generatorMessage").hidden = true;

        el("checkPassword").value = "";

        el("checkPassword").type = "password";

        el("togglePassword").textContent = "Show";

        renderStrength();

    };


    renderStrength();

})();