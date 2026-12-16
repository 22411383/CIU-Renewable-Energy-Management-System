
(() => {
    "use strict";

    const STORAGE_KEY = "ciu_renewable_energy_theme";
    const DEFAULT_THEME = "light";
    const VALID_THEMES = ["light", "dark"];

    let toggleButton = null;

    function isValidTheme(theme) {
        return VALID_THEMES.includes(theme);
    }

    function getSavedTheme() {
        try {
            const savedTheme = localStorage.getItem(STORAGE_KEY);
            return isValidTheme(savedTheme) ? savedTheme : DEFAULT_THEME;
        } catch (error) {
            return DEFAULT_THEME;
        }
    }

    function saveTheme(theme) {
        if (!isValidTheme(theme)) {
            return;
        }

        try {
            localStorage.setItem(STORAGE_KEY, theme);
        } catch (error) {
            console.warn("Could not save theme preference.");
        }
    }

    function applyTheme(theme) {
        if (!isValidTheme(theme)) {
            return;
        }

        document.documentElement.setAttribute("data-theme", theme);
        document.documentElement.setAttribute("data-bs-theme", theme);
    }

    function updateToggleButton(theme) {
        if (!toggleButton) {
            return;
        }

        const isDark = theme === "dark";

        toggleButton.textContent = isDark
            ? "☀️ Light Mode"
            : "🌙 Dark Mode";

        toggleButton.setAttribute("aria-pressed", String(isDark));
        toggleButton.setAttribute(
            "aria-label",
            isDark ? "Switch to light mode" : "Switch to dark mode"
        );
        toggleButton.setAttribute(
            "title",
            isDark ? "Switch to light mode" : "Switch to dark mode"
        );
    }

    function notifyThemeChange(theme) {
        document.dispatchEvent(
            new CustomEvent("ciu-theme-changed", {
                detail: { theme: theme }
            })
        );
    }

    function setTheme(theme, options = {}) {
        if (!isValidTheme(theme)) {
            return;
        }

        applyTheme(theme);
        saveTheme(theme);
        updateToggleButton(theme);

        if (options.notify !== false) {
            notifyThemeChange(theme);
        }
    }

    function createToggleButton() {
        const existingButton = document.getElementById("ciu-theme-toggle");

        if (existingButton) {
            toggleButton = existingButton;
            updateToggleButton(getSavedTheme());
            return;
        }

        toggleButton = document.createElement("button");
        toggleButton.id = "ciu-theme-toggle";
        toggleButton.type = "button";

        toggleButton.addEventListener("click", function () {
            const currentTheme =
                document.documentElement.getAttribute("data-theme")
                || getSavedTheme();

            const nextTheme =
                currentTheme === "dark" ? "light" : "dark";

            setTheme(nextTheme);
        });

        updateToggleButton(getSavedTheme());
        document.body.appendChild(toggleButton);
    }

    // Apply the saved theme immediately to reduce the flash of the wrong theme.
    const initialTheme = getSavedTheme();
    applyTheme(initialTheme);

    // Create the button after the document body is available.
    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            createToggleButton,
            { once: true }
        );
    } else {
        createToggleButton();
    }

    // Keep the button and page synchronized when another component changes the theme.
    document.addEventListener("ciu-theme-changed", function (event) {
        const theme = event.detail && event.detail.theme;

        if (!isValidTheme(theme)) {
            return;
        }

        applyTheme(theme);
        saveTheme(theme);
        updateToggleButton(theme);
    });

    // Synchronize the theme when the same site is changed in another browser tab.
    window.addEventListener("storage", function (event) {
        if (event.key !== STORAGE_KEY) {
            return;
        }

        const theme = isValidTheme(event.newValue)
            ? event.newValue
            : DEFAULT_THEME;

        applyTheme(theme);
        updateToggleButton(theme);
        notifyThemeChange(theme);
    });
})();
