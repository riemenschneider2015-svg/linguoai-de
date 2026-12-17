(() => {
  document.documentElement.classList.replace("no-js", "has-js");
  try {
    const preferredTheme = window.localStorage.getItem("linguoai-theme");
    if (preferredTheme === "dark" || preferredTheme === "light") {
      document.documentElement.setAttribute("data-theme", preferredTheme);
    }
  } catch (_themeError) {
    // Default theme attribute stays in place when storage is restricted.
  }
})();
