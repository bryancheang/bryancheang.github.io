(function () {
  var burger = document.querySelector("[data-menu]");
  var nav = document.querySelector(".nav");
  if (burger && nav) {
    burger.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      burger.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  var carousel = document.querySelector("[data-carousel]");
  if (carousel) {
    var slides = Array.prototype.slice.call(carousel.querySelectorAll(".endorse-slide"));
    var dots = Array.prototype.slice.call(carousel.querySelectorAll(".endorse-dot"));
    var index = 0;
    var timer = null;
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var startX = 0;

    function show(next) {
      index = (next + slides.length) % slides.length;
      slides.forEach(function (slide, i) {
        var active = i === index;
        slide.classList.toggle("is-active", active);
        slide.setAttribute("aria-hidden", active ? "false" : "true");
      });
      dots.forEach(function (dot, i) {
        var active = i === index;
        dot.classList.toggle("is-active", active);
        dot.setAttribute("aria-current", active ? "true" : "false");
      });
    }

    function stop() {
      if (timer) window.clearInterval(timer);
      timer = null;
    }

    function play() {
      if (reduce || timer) return;
      timer = window.setInterval(function () { show(index + 1); }, 7000);
    }

    carousel.querySelector("[data-prev]").addEventListener("click", function () { show(index - 1); });
    carousel.querySelector("[data-next]").addEventListener("click", function () { show(index + 1); });
    dots.forEach(function (dot, i) {
      dot.addEventListener("click", function () { show(i); });
    });
    carousel.addEventListener("mouseenter", stop);
    carousel.addEventListener("mouseleave", play);
    carousel.addEventListener("focusin", stop);
    carousel.addEventListener("focusout", function (event) {
      if (!carousel.contains(event.relatedTarget)) play();
    });
    carousel.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") { event.preventDefault(); show(index - 1); }
      if (event.key === "ArrowRight") { event.preventDefault(); show(index + 1); }
    });
    carousel.addEventListener("touchstart", function (event) {
      startX = event.changedTouches[0].clientX;
    }, { passive: true });
    carousel.addEventListener("touchend", function (event) {
      var delta = event.changedTouches[0].clientX - startX;
      if (Math.abs(delta) < 40) return;
      show(delta < 0 ? index + 1 : index - 1);
    }, { passive: true });
    play();
  }

  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var target = document.querySelector(button.getAttribute("data-copy"));
      if (!target) return;
      navigator.clipboard.writeText(target.textContent).then(function () {
        button.textContent = "Copied";
        setTimeout(function () { button.textContent = "Copy BibTeX"; }, 1600);
      });
    });
  });

  var filters = document.querySelector("[data-filters]");
  if (filters) {
    var items = Array.prototype.slice.call(document.querySelectorAll(".pub-item"));
    var typeButtons = Array.prototype.slice.call(filters.querySelectorAll("[data-type-filter]"));
    var tagButtons = Array.prototype.slice.call(filters.querySelectorAll("[data-tag-filter]"));
    var search = filters.querySelector("[data-search-filter]");
    var status = filters.querySelector("[data-filter-status]");
    var empty = document.querySelector("[data-filter-empty]");
    var activeType = "all";
    var activeTag = "";

    function setPressed(buttons, attr, value) {
      buttons.forEach(function (button) {
        button.setAttribute("aria-pressed", button.getAttribute(attr) === value ? "true" : "false");
      });
    }

    function apply() {
      var query = (search && search.value ? search.value : "").trim().toLowerCase();
      var shown = 0;
      items.forEach(function (item) {
        var typeOk = activeType === "all" || item.getAttribute("data-type") === activeType;
        var tags = (item.getAttribute("data-tags") || "").split(/\s+/);
        var tagOk = !activeTag || tags.indexOf(activeTag) !== -1;
        var textOk = !query || (item.getAttribute("data-search") || "").indexOf(query) !== -1;
        var visible = typeOk && tagOk && textOk;
        item.hidden = !visible;
        if (visible) shown += 1;
      });
      document.querySelectorAll("[data-pub-list] .pubs").forEach(function (list) {
        var any = Array.prototype.some.call(list.children, function (item) { return !item.hidden; });
        list.hidden = !any;
        var label = list.previousElementSibling;
        if (label && label.classList.contains("year-label")) label.hidden = !any;
      });
      document.querySelectorAll("[data-group]").forEach(function (group) {
        var any = Array.prototype.some.call(group.querySelectorAll(".pub-item"), function (item) { return !item.hidden; });
        group.hidden = !any;
      });
      document.querySelectorAll("[data-filter-tag]").forEach(function (button) {
        button.setAttribute("aria-pressed", button.getAttribute("data-filter-tag") === activeTag ? "true" : "false");
      });
      if (status) {
        status.textContent = shown === items.length ? "" : shown + (shown === 1 ? " publication" : " publications");
      }
      if (empty) empty.hidden = shown !== 0;
    }

    typeButtons.forEach(function (button) {
      button.addEventListener("click", function () {
        activeType = button.getAttribute("data-type-filter");
        setPressed(typeButtons, "data-type-filter", activeType);
        apply();
      });
    });
    function chooseTag(tag) {
      activeTag = activeTag === tag ? "" : tag;
      setPressed(tagButtons, "data-tag-filter", activeTag);
      apply();
    }
    tagButtons.forEach(function (button) {
      button.addEventListener("click", function () {
        chooseTag(button.getAttribute("data-tag-filter"));
      });
    });
    document.querySelectorAll("[data-filter-tag]").forEach(function (button) {
      button.addEventListener("click", function () {
        chooseTag(button.getAttribute("data-filter-tag"));
      });
    });
    if (search) search.addEventListener("input", apply);
  }

  document.querySelectorAll("[data-show-all]").forEach(function (button) {
    var section = button.closest("[data-media-section]");
    if (!section) return;
    section.classList.add("is-collapsed");
    button.addEventListener("click", function () {
      var open = section.classList.toggle("is-collapsed") === false;
      button.setAttribute("aria-expanded", open ? "true" : "false");
      button.textContent = open ? "Show fewer" : "Show all";
    });
  });

  document.querySelectorAll("[data-embed]").forEach(function (button) {
    button.addEventListener("click", function () {
      var id = button.getAttribute("data-embed");
      var frame = document.createElement("iframe");
      frame.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1";
      frame.title = button.getAttribute("aria-label").replace(/^Play /, "");
      frame.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
      frame.allowFullscreen = true;
      button.replaceWith(frame);
    });
  });
})();
