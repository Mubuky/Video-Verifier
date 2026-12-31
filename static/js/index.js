/* Progressive enhancement: navigation, scroll tables, and 3-column RL case switchers. */
(function () {
  'use strict';
  document.documentElement.classList.add('js');

  document.addEventListener('DOMContentLoaded', function () {
    var nav = document.querySelector('.site-nav');
    var toggle = document.getElementById('nav-toggle');
    var menu = document.getElementById('nav-menu');
    var research = document.getElementById('research-navigation');
    var researchToggle = document.getElementById('research-toggle');

    function setResearch(open) {
      if (!research || !researchToggle) return;
      research.classList.toggle('is-open', open);
      researchToggle.setAttribute('aria-expanded', String(open));
    }
    function setMenu(open) {
      if (!toggle || !menu) return;
      menu.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', String(open));
      toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
      if (!open) setResearch(false);
    }

    if (toggle && menu) {
      toggle.addEventListener('click', function () { setMenu(!menu.classList.contains('is-open')); });
      window.matchMedia('(min-width: 769px)').addEventListener('change', function () { setMenu(false); });
    }
    if (research && researchToggle) {
      researchToggle.addEventListener('click', function () { setResearch(!research.classList.contains('is-open')); });
    }
    if (nav) {
      nav.querySelectorAll('a[href]').forEach(function (link) {
        link.addEventListener('click', function () { setMenu(false); });
      });
      document.addEventListener('click', function (event) {
        if (!nav.contains(event.target)) setMenu(false);
      });
      document.addEventListener('keydown', function (event) {
        if (event.key !== 'Escape') return;
        if (research && research.classList.contains('is-open')) {
          setResearch(false);
          researchToggle.focus();
        } else if (menu && menu.classList.contains('is-open')) {
          setMenu(false);
          toggle.focus();
        }
      });
      nav.addEventListener('focusout', function () {
        window.setTimeout(function () {
          if (!nav.contains(document.activeElement)) setMenu(false);
        }, 0);
      });
    }

    document.querySelectorAll('[data-scroll-table]').forEach(function (shell) {
      var wrapper = shell.querySelector('.table-wrapper');
      if (!wrapper) return;
      var hintId = wrapper.getAttribute('aria-describedby');
      var hint = hintId ? document.getElementById(hintId) : null;
      var rowLabel = wrapper.querySelector('.sticky-column');
      function updateScrollState() {
        var maxScroll = wrapper.scrollWidth - wrapper.clientWidth;
        var overflow = maxScroll > 1;
        shell.dataset.scrollable = String(overflow);
        shell.dataset.atEnd = String(wrapper.scrollLeft >= maxScroll - 1);
        if (rowLabel) {
          shell.style.setProperty('--sticky-column-width', rowLabel.getBoundingClientRect().width + 'px');
        }
        if (hint) {
          hint.hidden = !overflow;
          if (overflow) wrapper.setAttribute('aria-describedby', hintId);
          else wrapper.removeAttribute('aria-describedby');
        }
      }
      wrapper.addEventListener('scroll', updateScrollState, { passive: true });
      if ('ResizeObserver' in window) {
        var observer = new ResizeObserver(updateScrollState);
        observer.observe(wrapper);
        var table = wrapper.querySelector('table');
        if (table) observer.observe(table);
      } else {
        window.addEventListener('resize', updateScrollState);
      }
      if (document.fonts) document.fonts.ready.then(updateScrollState);
      updateScrollState();
    });

    /* Synchronized 3-video case switcher for closed-loop RL rows. */
    document.querySelectorAll('[data-case-group]').forEach(function (group) {
      var buttons = group.querySelectorAll('[data-case]');
      var items = group.querySelectorAll('.video-item');
      buttons.forEach(function (btn) {
        btn.addEventListener('click', function () {
          var slots;
          try { slots = JSON.parse(btn.getAttribute('data-case')); } catch (e) { return; }
          buttons.forEach(function (b) {
            var active = b === btn;
            b.classList.toggle('is-active', active);
            b.setAttribute('aria-pressed', String(active));
          });
          items.forEach(function (item, idx) {
            var cfg = slots[idx];
            if (!cfg) return;
            var arm = item.querySelector('.video-arm');
            var vid = item.querySelector('video');
            var note = item.querySelector('.video-note');
            if (arm && cfg.arm) {
              arm.textContent = cfg.arm;
              arm.className = 'video-arm' + (cfg.tone ? ' video-arm--' + cfg.tone : '');
            }
            if (note && cfg.note !== undefined) {
              note.innerHTML = cfg.note;
            }
            if (vid && cfg.src) {
              if (vid.getAttribute('src') !== cfg.src) {
                vid.setAttribute('src', cfg.src);
                vid.load();
              } else {
                vid.currentTime = 0;
              }
              var p = vid.play();
              if (p && typeof p.catch === 'function') p.catch(function () {});
            }
          });
        });
      });
    });
  });
}());
