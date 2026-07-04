(function () {
    "use strict";

    const currency = new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
    });

    document.querySelectorAll("[data-back-button]").forEach((button) => {
        button.addEventListener("click", () => {
            if (window.history.length > 1) {
                window.history.back();
            } else {
                window.location.href = "/invoices";
            }
        });
    });

    document.querySelectorAll("form").forEach((form) => {
        form.addEventListener("submit", () => {
            const button = form.querySelector('button[type="submit"]');
            if (!button || !form.checkValidity()) return;
            button.disabled = true;
            button.dataset.originalText = button.textContent.trim();
            button.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>Working…';
        });
    });

    document.querySelectorAll("[data-autocomplete]").forEach((input) => {
        const values = JSON.parse(input.dataset.autocomplete || "[]");
        let activeIndex = -1;
        const wrapper = document.createElement("div");
        wrapper.className = "autocomplete-menu shadow-sm";
        wrapper.setAttribute("role", "listbox");
        input.parentElement.classList.add("position-relative");
        input.insertAdjacentElement("afterend", wrapper);

        function hide() {
            wrapper.innerHTML = "";
            wrapper.classList.remove("show");
            activeIndex = -1;
        }

        function choose(value) {
            input.value = value;
            hide();
            input.focus();
        }

        function render() {
            const term = input.value.trim().toLowerCase();
            const matches = values
                .filter((value) => value.toLowerCase().includes(term))
                .slice(0, 8);
            wrapper.innerHTML = "";
            if (!term || !matches.length) {
                hide();
                return;
            }
            matches.forEach((value, index) => {
                const item = document.createElement("button");
                item.type = "button";
                item.className = "autocomplete-item";
                item.setAttribute("role", "option");
                item.textContent = value;
                item.addEventListener("mousedown", (event) => {
                    event.preventDefault();
                    choose(value);
                });
                if (index === activeIndex) item.classList.add("active");
                wrapper.appendChild(item);
            });
            wrapper.classList.add("show");
        }

        input.addEventListener("input", () => {
            activeIndex = -1;
            render();
        });
        input.addEventListener("keydown", (event) => {
            const items = [...wrapper.querySelectorAll(".autocomplete-item")];
            if (!items.length) return;
            if (event.key === "ArrowDown") {
                event.preventDefault();
                activeIndex = (activeIndex + 1) % items.length;
                render();
            } else if (event.key === "ArrowUp") {
                event.preventDefault();
                activeIndex = (activeIndex - 1 + items.length) % items.length;
                render();
            } else if (event.key === "Enter" && activeIndex >= 0) {
                event.preventDefault();
                choose(items[activeIndex].textContent);
            } else if (event.key === "Escape") {
                hide();
            }
        });
        input.addEventListener("blur", () => window.setTimeout(hide, 120));
    });

    document.querySelectorAll("[data-drop-zone]").forEach((zone) => {
        const input = zone.querySelector('input[type="file"]');
        const label = zone.querySelector("[data-file-label]");
        const progress = document.querySelector("[data-upload-progress]");
        ["dragenter", "dragover"].forEach((eventName) => {
            zone.addEventListener(eventName, (event) => {
                event.preventDefault();
                zone.classList.add("drag-active");
            });
        });
        ["dragleave", "drop"].forEach((eventName) => {
            zone.addEventListener(eventName, (event) => {
                event.preventDefault();
                zone.classList.remove("drag-active");
            });
        });
        zone.addEventListener("drop", (event) => {
            if (event.dataTransfer.files.length) {
                input.files = event.dataTransfer.files;
                label.textContent = event.dataTransfer.files[0].name;
            }
        });
        input.addEventListener("change", () => {
            label.textContent = input.files.length ? input.files[0].name : "No file selected";
        });
        zone.closest("form")?.addEventListener("submit", () => {
            if (progress) progress.classList.remove("d-none");
        });
    });

    document.querySelectorAll("[data-copy-report]").forEach((button) => {
        button.addEventListener("click", async () => {
            const target = document.querySelector(button.dataset.copyReport);
            if (!target) return;
            await navigator.clipboard.writeText(target.innerText.trim());
            showToast("Report copied", "The visible report has been copied to clipboard.", "success");
        });
    });

    document.querySelectorAll("[data-print-report]").forEach((button) => {
        button.addEventListener("click", () => window.print());
    });

    document.querySelectorAll("[data-download-csv]").forEach((button) => {
        button.addEventListener("click", () => {
            const table = document.querySelector(button.dataset.downloadCsv);
            if (!table) return;
            const rows = [...table.querySelectorAll("tr")].map((row) =>
                [...row.children]
                    .map((cell) => `"${cell.innerText.replaceAll('"', '""').trim()}"`)
                    .join(",")
            );
            const blob = new Blob([rows.join("\n")], { type: "text/csv" });
            const link = document.createElement("a");
            link.href = URL.createObjectURL(blob);
            link.download = button.dataset.filename || "report.csv";
            link.click();
            URL.revokeObjectURL(link.href);
        });
    });

    document.querySelectorAll("[data-money]").forEach((element) => {
        const value = Number(element.dataset.money);
        if (!Number.isNaN(value)) element.textContent = currency.format(value);
    });

    function showToast(title, message, tone) {
        const root = document.querySelector("[data-toast-root]");
        if (!root || !window.bootstrap) return;
        const toast = document.createElement("div");
        toast.className = `toast border-${tone}`;
        toast.innerHTML = `
            <div class="toast-header text-${tone}">
                <strong class="me-auto">${title}</strong>
                <button class="btn-close" data-bs-dismiss="toast" type="button" aria-label="Close"></button>
            </div>
            <div class="toast-body">${message}</div>
        `;
        root.appendChild(toast);
        const instance = new bootstrap.Toast(toast, { delay: 3500 });
        instance.show();
        toast.addEventListener("hidden.bs.toast", () => toast.remove());
    }
})();
