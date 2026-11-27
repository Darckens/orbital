(function () {
    "use strict";

    var largeurMobile = 860;

    // Mise en page mobile sous 860 pixels de large, bureau au-delà.
    function appliquerMode() {
        document.documentElement.className = window.innerWidth <= largeurMobile ? "mobile" : "bureau";
    }

    appliquerMode();
    window.addEventListener("resize", appliquerMode);

    document.addEventListener("DOMContentLoaded", function () {
        appliquerMode();

        var colonne = document.querySelector(".colonne-gauche");
        var menu = document.getElementById("menu");
        var boutonMenu = document.querySelector(".bouton-menu");
        if (colonne && menu && boutonMenu) {
            boutonMenu.addEventListener("click", function () {
                var ouvert = colonne.classList.toggle("ouvert");
                boutonMenu.setAttribute("aria-expanded", ouvert ? "true" : "false");
            });

            document.addEventListener("click", function (evenement) {
                if (!menu.contains(evenement.target) && !boutonMenu.contains(evenement.target)) {
                    colonne.classList.remove("ouvert");
                    boutonMenu.setAttribute("aria-expanded", "false");
                }
            });
        }

        var filtres = document.querySelector(".filtres");
        if (filtres) {
            filtres.querySelectorAll("select, input[type=checkbox]").forEach(function (champ) {
                champ.addEventListener("change", function () {
                    filtres.submit();
                });
            });
        }

        var code = document.getElementById("code");
        if (code) {
            code.addEventListener("input", function () {
                var debut = code.selectionStart;
                code.value = code.value.toUpperCase();
                code.setSelectionRange(debut, debut);
            });
        }

        var invalide = document.querySelector(".champ-invalide input, .champ-invalide select, .champ-invalide textarea");
        if (invalide) {
            invalide.focus();
        }

        document.querySelectorAll("form[data-confirmation]").forEach(function (formulaire) {
            formulaire.addEventListener("submit", function (evenement) {
                if (!confirm(formulaire.dataset.confirmation)) {
                    evenement.preventDefault();
                }
            });
        });
    });
})();