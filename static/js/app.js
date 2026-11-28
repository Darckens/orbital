(function () {
    "use strict";

    var mobileWidth = 860;

    // Mobile layout under 860 pixels wide, desktop above.
    function applyLayout() {
        document.documentElement.className = window.innerWidth <= mobileWidth ? "mobile" : "desktop";
    }

    applyLayout();
    window.addEventListener("resize", applyLayout);

    document.addEventListener("DOMContentLoaded", function () {
        applyLayout();

        var sidebar = document.querySelector(".sidebar");
        var menu = document.getElementById("menu");
        var menuButton = document.querySelector(".menu-button");
        if (sidebar && menu && menuButton) {
            menuButton.addEventListener("click", function () {
                var open = sidebar.classList.toggle("open");
                menuButton.setAttribute("aria-expanded", open ? "true" : "false");
            });

            document.addEventListener("click", function (event) {
                if (!menu.contains(event.target) && !menuButton.contains(event.target)) {
                    sidebar.classList.remove("open");
                    menuButton.setAttribute("aria-expanded", "false");
                }
            });
        }

        var filters = document.querySelector(".filters");
        if (filters) {
            filters.querySelectorAll("select, input[type=checkbox]").forEach(function (field) {
                field.addEventListener("change", function () {
                    filters.submit();
                });
            });
        }

        var code = document.getElementById("code");
        if (code) {
            code.addEventListener("input", function () {
                var start = code.selectionStart;
                code.value = code.value.toUpperCase();
                code.setSelectionRange(start, start);
            });
        }

        var invalid = document.querySelector(".field-invalid input, .field-invalid select, .field-invalid textarea");
        if (invalid) {
            invalid.focus();
        }

        document.querySelectorAll("form[data-confirmation]").forEach(function (form) {
            form.addEventListener("submit", function (event) {
                if (!confirm(form.dataset.confirmation)) {
                    event.preventDefault();
                }
            });
        });
    });
})();
