// Ask before deleting.
document.querySelectorAll("form[data-confirm]").forEach(function (form) {
  form.addEventListener("submit", function (event) {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});

// "Mark all present" on the attendance page.
document.querySelectorAll("[data-mark-all]").forEach(function (button) {
  button.addEventListener("click", function () {
    document.querySelectorAll('input[type="radio"][value="' + button.dataset.markAll + '"]')
      .forEach(function (radio) { radio.checked = true; });
  });
});
