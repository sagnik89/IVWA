/* ==================================================================
   main.js — navigation, reveals, application form, player access
   ================================================================== */
(function () {
  "use strict";

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  };

  /* ------------------------------------------------------------------
     Mobile navigation
     ------------------------------------------------------------------ */
  var toggle = $(".nav-toggle");
  var links = $("#nav-links");

  if (toggle && links) {
    toggle.addEventListener("click", function () {
      var open = links.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.textContent = open ? "Close" : "Menu";
    });

    links.addEventListener("click", function (event) {
      if (event.target.closest("a")) {
        links.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
        toggle.textContent = "Menu";
      }
    });
  }

  /* ------------------------------------------------------------------
     Scroll reveals
     ------------------------------------------------------------------ */
  var revealables = $$(".reveal");

  if (revealables.length && "IntersectionObserver" in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });

    revealables.forEach(function (el) { observer.observe(el); });
  } else {
    revealables.forEach(function (el) { el.classList.add("is-visible"); });
  }

  /* ------------------------------------------------------------------
     Application form — demo only, nothing is transmitted
     ------------------------------------------------------------------ */
  var form = $("#apply-form");

  if (form) {
    var msg = $("#apply-msg");

    form.addEventListener("submit", function (event) {
      event.preventDefault();

      var name = $("#name");
      var email = $("#email");
      var age = $("#age");
      var consent = $("#consent");

      var valid = true;
      [name, email, age].forEach(function (field) {
        if (field && !field.value.trim()) {
          valid = false;
          field.setAttribute("aria-invalid", "true");
        } else if (field) {
          field.removeAttribute("aria-invalid");
        }
      });

      if (age && age.value && (Number(age.value) < 18 || Number(age.value) > 99)) {
        valid = false;
        age.setAttribute("aria-invalid", "true");
      }

      if (consent && !consent.checked) {
        valid = false;
      }

      if (!valid) {
        msg.dataset.state = "error";
        msg.textContent = "Some fields are missing or out of range. The field does not forgive incomplete entries.";
        return;
      }

      msg.dataset.state = "ok";
      msg.textContent = "Application received. Keep your card close. Nothing was sent anywhere.";
      form.reset();
    });
  }

  /* ------------------------------------------------------------------
     Player access
     The programme only admits one number. Everything else is noise.
     ------------------------------------------------------------------ */
  var PASS = "U0cze2gzNHZ5X30=";

  function decodePass() {
    return atob(PASS);
  }

  if (location.hash === "#456") {
    var slot = $("#pass-slot");
    if (slot) {
      slot.hidden = false;
      slot.textContent = decodePass();
    }
    console.log(
      "%cACCESS GRANTED — player 456",
      "color:#00e0c6;font-weight:700;letter-spacing:1px"
    );
  } else if (location.hash) {
    console.log(
      "%cACCESS DENIED — you are not player 456",
      "color:#ff2e88;font-weight:700"
    );
  }
})();
