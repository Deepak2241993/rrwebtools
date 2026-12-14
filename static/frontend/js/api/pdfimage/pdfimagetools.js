(() => {

    const searchInput = document.getElementById("toolSearch");

    const tabs = document.querySelectorAll(".pdfimage-tab");

    const tools = document.querySelectorAll(".pdfimage-tool-item");

    const pdfSection = document.getElementById("pdfToolsSection");

    const imageSection = document.getElementById("imageToolsSection");

    const noToolsFound = document.getElementById("noToolsFound");

    let activeFilter = "all";


    // Count Available Tools

    const availableTools = document.querySelectorAll(
        ".pdfimage-tool-item a.pdfimage-tool-link"
    );

    document.getElementById("availableToolCount").textContent =
        availableTools.length;


    // Search and Filter Tools

    function filterTools() {

        const keyword = searchInput.value.trim().toLowerCase();

        let pdfCount = 0;

        let imageCount = 0;

        tools.forEach(tool => {

            const category = tool.dataset.category;

            const searchText = tool.dataset.search;

            const available = tool.querySelector(
                "a.pdfimage-tool-link"
            ) !== null;

            const matchSearch = searchText.includes(keyword);

            const matchCategory =

                activeFilter === "all"

                || activeFilter === category

                || (
                    activeFilter === "available"
                    && available
                );

            const visible = matchSearch && matchCategory;

            tool.hidden = !visible;

            if (visible) {

                if (category === "pdf") {

                    pdfCount++;

                } else if (category === "image") {

                    imageCount++;

                }

            }

        });

        pdfSection.hidden = pdfCount === 0;

        imageSection.hidden = imageCount === 0;

        noToolsFound.hidden = (pdfCount + imageCount) > 0;

    }


    // Search Event

    searchInput.addEventListener("input", filterTools);


    // Category Tabs

    tabs.forEach(tab => {

        tab.addEventListener("click", () => {

            tabs.forEach(item => {

                item.classList.remove("active");

            });

            tab.classList.add("active");

            activeFilter = tab.dataset.filter;

            filterTools();

        });

    });


    // Initial Load

    filterTools();

})();