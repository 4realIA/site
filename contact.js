// Builds email links at runtime so the address isn't sitting in the HTML for scrapers.
// Any element with class "email-slot" becomes a mailto button. Optional attributes:
//   data-subject  the email subject line
//   data-label    the button text (default "Email me")
//   data-quiet    present → outlined button style
(function () {
  var user = "andy";
  var host = ["dmd4life", "tech"].join(".");
  var addr = user + "@" + host;
  var slots = document.querySelectorAll(".email-slot");
  for (var i = 0; i < slots.length; i++) {
    var slot = slots[i];
    var subject = slot.getAttribute("data-subject") || "Hello from dmd4life.tech";
    var a = document.createElement("a");
    a.className = slot.hasAttribute("data-quiet") ? "button button-quiet" : "button";
    a.href = "mailto:" + addr + "?subject=" + encodeURIComponent(subject);
    a.textContent = slot.getAttribute("data-label") || "Email me";
    a.title = addr;
    slot.replaceWith(a);
  }
})();
