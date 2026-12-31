(function () {
  var root = document.documentElement;
  var saved = localStorage.getItem("mirror-room-theme");
  if (saved === "dark" || (!saved && window.matchMedia("(prefers-color-scheme: dark)").matches)) {
    root.setAttribute("data-theme", "dark");
  }
  var btn = document.getElementById("themeToggle");
  if (btn) {
    btn.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("mirror-room-theme", next);
    });
  }
  document.querySelectorAll(".copy-btn").forEach(function (b) {
    b.addEventListener("click", function () {
      var code = b.closest(".code-block").querySelector("code");
      if (!code) return;
      navigator.clipboard.writeText(code.innerText).then(function () {
        b.textContent = "已复制";
        setTimeout(function () { b.textContent = "复制"; }, 1400);
      });
    });
  });
})();
