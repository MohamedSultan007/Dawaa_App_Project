/* Dawaa website: theme toggle, rotary screenshot drawer, and image lightbox.
   Loaded in <head> so saved theme choice applies before the first paint. */
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.add("js");

  function readPref(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function writePref(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch (error) {
      /* Storage is blocked: the choice lasts for this page only. */
    }
  }

  /* Theme: Light is the default; only a saved choice overrides it. */
  function applyStoredTheme() {
    var saved = readPref("dawaa-theme");
    if (saved === "light" || saved === "dark") {
      root.setAttribute("data-theme", saved);
    }
  }

  function syncThemeControls() {
    var button = document.querySelector("[data-theme-toggle]");
    var meta = document.querySelector('meta[name="theme-color"]');
    var isDark = root.getAttribute("data-theme") === "dark";
    if (button) {
      button.setAttribute("aria-pressed", String(isDark));
      button.setAttribute(
        "aria-label",
        isDark ? "Switch to Light mode" : "Switch to Graphite Dark mode"
      );
    }
    if (meta) {
      meta.setAttribute("content", window.getComputedStyle(root).getPropertyValue("--bg").trim());
    }
  }

  function initTheme() {
    var button = document.querySelector("[data-theme-toggle]");
    if (button) {
      button.addEventListener("click", function () {
        var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        root.setAttribute("data-theme", next);
        writePref("dawaa-theme", next);
        syncThemeControls();
      });
    }
    syncThemeControls();
  }

  /* Rotary screenshot drawer + linked lightbox navigation. */
  function initGalleryAndLightbox() {
    var dialog = document.querySelector("[data-lightbox-dialog]");
    var hasDialog = dialog && typeof dialog.showModal === "function";
    var lbImage = hasDialog ? dialog.querySelector("img") : null;
    var lbCaption = hasDialog ? dialog.querySelector("[data-lightbox-caption]") : null;
    var lbPrev = hasDialog ? dialog.querySelector("[data-lightbox-prev]") : null;
    var lbNext = hasDialog ? dialog.querySelector("[data-lightbox-next]") : null;
    var opener = null;
    var activeGalleryIndex = null;
    var savedScrollY = 0;
    var scrollLocked = false;

    function lockPageScroll() {
      if (scrollLocked) {
        return;
      }
      savedScrollY = window.scrollY || window.pageYOffset || 0;
      var scrollbarWidth = window.innerWidth - document.documentElement.clientWidth;
      root.style.overflow = "hidden";
      root.style.overscrollBehavior = "none";
      if (scrollbarWidth > 0) {
        document.body.style.paddingRight = scrollbarWidth + "px";
      }
      document.body.style.position = "fixed";
      document.body.style.top = -savedScrollY + "px";
      document.body.style.left = "0";
      document.body.style.right = "0";
      document.body.style.width = "100%";
      document.body.style.overflow = "hidden";
      document.body.style.overscrollBehavior = "none";
      scrollLocked = true;
    }

    function unlockPageScroll() {
      if (!scrollLocked) {
        return;
      }
      var restoreY = savedScrollY;
      root.style.overflow = "";
      root.style.overscrollBehavior = "";
      document.body.style.position = "";
      document.body.style.top = "";
      document.body.style.left = "";
      document.body.style.right = "";
      document.body.style.width = "";
      document.body.style.paddingRight = "";
      document.body.style.overflow = "";
      document.body.style.overscrollBehavior = "";
      scrollLocked = false;
      try {
        window.scrollTo({ top: restoreY, behavior: "instant" });
      } catch (error) {
        window.scrollTo(0, restoreY);
      }
    }

    var drawer = document.querySelector("[data-drawer]");
    var slides = drawer ? Array.prototype.slice.call(drawer.querySelectorAll("[data-slide]")) : [];
    var tabs = drawer ? Array.prototype.slice.call(drawer.querySelectorAll("[data-drawer-tab]")) : [];
    var stage = drawer ? drawer.querySelector("[data-drawer-stage]") : null;
    var prevBtn = drawer ? drawer.querySelector("[data-drawer-prev]") : null;
    var nextBtn = drawer ? drawer.querySelector("[data-drawer-next]") : null;
    var titleEl = drawer ? drawer.querySelector("[data-drawer-title]") : null;
    var captionEl = drawer ? drawer.querySelector("[data-drawer-caption]") : null;
    var countEl = drawer ? drawer.querySelector("[data-drawer-count]") : null;
    var currentIndex = 0;
    var dragSuppressClick = false;

    function pad2(n) {
      return n < 10 ? "0" + n : String(n);
    }

    function positionName(offset, total) {
      if (offset === 0) {
        return "center";
      }
      if (offset === 1) {
        return "next-1";
      }
      if (offset === total - 1) {
        return "prev-1";
      }
      if (offset === 2) {
        return "next-2";
      }
      if (offset === total - 2) {
        return "prev-2";
      }
      return "back";
    }

    function renderDrawer() {
      var total = slides.length;
      if (!total) {
        return;
      }
      slides.forEach(function (slide, idx) {
        var offset = (idx - currentIndex + total) % total;
        var pos = positionName(offset, total);
        slide.setAttribute("data-pos", pos);
        slide.setAttribute("aria-hidden", pos === "back" ? "true" : "false");
        var link = slide.querySelector("a");
        if (link) {
          link.tabIndex = pos === "center" ? 0 : -1;
        }
      });

      var active = slides[currentIndex];
      if (titleEl) {
        titleEl.textContent = active.getAttribute("data-title") || "";
      }
      if (captionEl) {
        captionEl.textContent = active.getAttribute("data-caption") || "";
      }
      if (countEl) {
        countEl.textContent = pad2(currentIndex + 1) + " / " + pad2(total);
      }

      tabs.forEach(function (tab, idx) {
        tab.setAttribute("aria-selected", String(idx === currentIndex));
      });
    }

    function goTo(index) {
      var total = slides.length;
      if (!total) {
        return;
      }
      currentIndex = ((index % total) + total) % total;
      renderDrawer();
    }

    function showLightboxForLink(link, galleryIdx) {
      if (!hasDialog || !link) {
        return;
      }
      var img = link.querySelector("img");
      var isWide = link.hasAttribute("data-lightbox-wide");
      dialog.classList.toggle("lightbox--wide", isWide);
      lbImage.src = link.getAttribute("href");
      lbImage.alt = img ? img.alt : "";
      if (img) {
        lbImage.width = img.width || 800;
        lbImage.height = img.height || 1642;
      }
      lbCaption.textContent = link.getAttribute("data-caption") || "";

      if (typeof galleryIdx === "number" && slides.length > 1) {
        activeGalleryIndex = galleryIdx;
        if (lbPrev) {
          lbPrev.hidden = false;
        }
        if (lbNext) {
          lbNext.hidden = false;
        }
      } else {
        activeGalleryIndex = null;
        if (lbPrev) {
          lbPrev.hidden = true;
        }
        if (lbNext) {
          lbNext.hidden = true;
        }
      }

      if (!dialog.open) {
        lockPageScroll();
        dialog.showModal();
      }
      dialog.scrollTop = 0;
    }

    function stepLightbox(delta) {
      if (activeGalleryIndex === null || !slides.length) {
        return;
      }
      goTo(activeGalleryIndex + delta);
      var targetSlide = slides[currentIndex];
      var link = targetSlide ? targetSlide.querySelector("a[data-lightbox]") : null;
      opener = link;
      showLightboxForLink(link, currentIndex);
    }

    if (drawer && slides.length) {
      renderDrawer();

      if (prevBtn) {
        prevBtn.addEventListener("click", function () {
          goTo(currentIndex - 1);
        });
      }
      if (nextBtn) {
        nextBtn.addEventListener("click", function () {
          goTo(currentIndex + 1);
        });
      }

      tabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
          var target = parseInt(tab.getAttribute("data-drawer-tab"), 10);
          if (!isNaN(target)) {
            goTo(target);
          }
        });
      });

      drawer.addEventListener("keydown", function (event) {
        if (event.key === "ArrowLeft") {
          event.preventDefault();
          goTo(currentIndex - 1);
        } else if (event.key === "ArrowRight") {
          event.preventDefault();
          goTo(currentIndex + 1);
        }
      });

      /* Pointer swipe support (mouse drag and touch swipe) */
      if (stage) {
        var pointerDown = false;
        var pointerId = null;
        var startX = 0;
        var startY = 0;

        stage.addEventListener("pointerdown", function (event) {
          if (event.target.closest(".drawer-nav")) {
            return;
          }
          if (event.pointerType === "mouse" && event.button !== 0) {
            return;
          }
          pointerDown = true;
          pointerId = event.pointerId;
          startX = event.clientX;
          startY = event.clientY;
          dragSuppressClick = false;
        });

        stage.addEventListener("pointerup", function (event) {
          if (!pointerDown || event.pointerId !== pointerId) {
            return;
          }
          var dx = event.clientX - startX;
          var dy = event.clientY - startY;
          pointerDown = false;
          pointerId = null;
          if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) {
            dragSuppressClick = true;
            goTo(dx < 0 ? currentIndex + 1 : currentIndex - 1);
            window.setTimeout(function () {
              dragSuppressClick = false;
            }, 60);
          }
        });

        stage.addEventListener("pointercancel", function () {
          pointerDown = false;
          pointerId = null;
        });
      }
    }

    if (hasDialog) {
      Array.prototype.forEach.call(document.querySelectorAll("a[data-lightbox]"), function (link) {
        link.addEventListener("click", function (event) {
          if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
            return;
          }
          if (dragSuppressClick) {
            event.preventDefault();
            dragSuppressClick = false;
            return;
          }

          var galleryAttr = link.getAttribute("data-lightbox-gallery");
          if (galleryAttr !== null) {
            var idx = parseInt(galleryAttr, 10);
            if (!isNaN(idx) && idx !== currentIndex) {
              /* Clicking a peeking side screenshot rotates it into focus first. */
              event.preventDefault();
              goTo(idx);
              return;
            }
            event.preventDefault();
            opener = link;
            showLightboxForLink(link, idx);
            return;
          }

          event.preventDefault();
          opener = link;
          showLightboxForLink(link, null);
        });
      });

      dialog.addEventListener("click", function (event) {
        var target = event.target;
        if (target.closest("[data-lightbox-prev]")) {
          stepLightbox(-1);
          return;
        }
        if (target.closest("[data-lightbox-next]")) {
          stepLightbox(1);
          return;
        }
        if (target === dialog || target === lbImage || target.closest("[data-lightbox-close]")) {
          dialog.close();
        }
      });

      dialog.addEventListener("keydown", function (event) {
        if (activeGalleryIndex === null) {
          return;
        }
        if (event.key === "ArrowLeft") {
          event.preventDefault();
          stepLightbox(-1);
        } else if (event.key === "ArrowRight") {
          event.preventDefault();
          stepLightbox(1);
        }
      });

      dialog.addEventListener("cancel", function () {
        unlockPageScroll();
      });

      dialog.addEventListener("close", function () {
        unlockPageScroll();
        if (opener) {
          opener.focus({ preventScroll: true });
        }
      });
    }
  }

  applyStoredTheme();

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initGalleryAndLightbox();
  });

  /* Going Back can restore a cached page, so reapply the saved theme. */
  window.addEventListener("pageshow", function (event) {
    if (!event.persisted) {
      return;
    }
    applyStoredTheme();
    syncThemeControls();
  });
})();
