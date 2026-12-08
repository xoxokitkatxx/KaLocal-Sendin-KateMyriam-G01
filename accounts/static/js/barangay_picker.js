(function () {
  'use strict';

  function haversineKm(lat1, lng1, lat2, lng2) {
    const R = 6371.0088;
    const toRad = function (d) { return (d * Math.PI) / 180; };
    const dLat = toRad(lat2 - lat1);
    const dLng = toRad(lng2 - lng1);
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return R * 2 * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  /* ========================================================================
     1. Reusable "Where should we look?" Barangay Picker Modal
     ======================================================================== */
  const modalEl = document.getElementById('barangayPickerModal');
  if (modalEl && window.bootstrap) {
    const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
    const stepChoose = document.getElementById('kl-bp-step-choose');
    const stepType = document.getElementById('kl-bp-step-type');
    const statusBox = document.getElementById('kl-bp-status');
    const inputEl = document.getElementById('kl-bp-input');
    const errorEl = document.getElementById('kl-bp-error');
    const options = Array.from(document.querySelectorAll('#kl-bp-datalist option')).map(function (opt) {
      return {
        id: opt.getAttribute('data-id'),
        name: opt.getAttribute('data-name') || opt.value,
        label: opt.value,
        lat: parseFloat(opt.getAttribute('data-lat')),
        lng: parseFloat(opt.getAttribute('data-lng')),
      };
    });

    let activeTrigger = null;

    function showStatus(msg, isError) {
      statusBox.textContent = msg;
      statusBox.classList.toggle('kl-note--error', Boolean(isError));
      statusBox.hidden = !msg;
    }

    function showStep(which) {
      stepChoose.hidden = which !== 'choose';
      stepType.hidden = which !== 'type';
      errorEl.hidden = true;
      if (which === 'type') {
        setTimeout(function () { inputEl.focus(); }, 60);
      }
    }

    function applyBarangay(brgy) {
      if (!activeTrigger || !brgy) return;
      const mode = activeTrigger.getAttribute('data-bp-mode');
      if (mode === 'navigate') {
        const baseUrl = activeTrigger.getAttribute('data-bp-url') || window.location.pathname;
        const param = activeTrigger.getAttribute('data-bp-param') || 'barangay';
        modal.hide();
        window.location.href = baseUrl + '?' + encodeURIComponent(param) + '=' + encodeURIComponent(brgy.id);
      } else {
        const hiddenSel = activeTrigger.getAttribute('data-bp-target-id');
        const displaySel = activeTrigger.getAttribute('data-bp-display-id');
        const hiddenInput = hiddenSel ? document.getElementById(hiddenSel) : null;
        const displayInput = displaySel ? document.getElementById(displaySel) : null;
        if (hiddenInput) hiddenInput.value = brgy.id;
        if (displayInput) displayInput.value = brgy.label;
        modal.hide();
      }
    }

    // Open modal from any trigger (Change Location button OR Location text input)
    document.addEventListener('click', function (e) {
      const trigger = e.target.closest('[data-kl-brgy-picker]');
      if (!trigger) return;
      e.preventDefault();
      activeTrigger = trigger;
      showStatus('', false);
      showStep('choose');
      const currentVal = trigger.value || trigger.getAttribute('data-bp-current') || '';
      inputEl.value = currentVal;
      modal.show();
    });

    // Keyboard open when pressing Enter/Space on a readonly picker input
    document.addEventListener('keydown', function (e) {
      const trigger = e.target.closest('input[data-kl-brgy-picker]');
      if (!trigger) return;
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        trigger.click();
      }
    });

    document.getElementById('kl-bp-type-open').addEventListener('click', function () {
      showStatus('', false);
      showStep('type');
    });
    document.getElementById('kl-bp-back').addEventListener('click', function () {
      showStatus('', false);
      showStep('choose');
    });

    function confirmTyped() {
      const q = (inputEl.value || '').trim().toLowerCase();
      const match = options.find(function (o) {
        return o.label.toLowerCase() === q || o.name.toLowerCase() === q;
      }) || options.find(function (o) {
        return q.length >= 2 && o.name.toLowerCase().indexOf(q) !== -1;
      });
      if (!match) {
        errorEl.hidden = false;
        inputEl.focus();
        return;
      }
      errorEl.hidden = true;
      applyBarangay(match);
    }

    document.getElementById('kl-bp-confirm').addEventListener('click', confirmTyped);
    inputEl.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        confirmTyped();
      }
    });

    document.getElementById('kl-bp-live-btn').addEventListener('click', function () {
      if (!navigator.geolocation) {
        showStatus('Live location is not supported by your browser. Try typing your barangay instead.', true);
        return;
      }
      showStatus('Detecting your nearest Cebu City barangay...', false);
      navigator.geolocation.getCurrentPosition(
        function (pos) {
          const uLat = pos.coords.latitude;
          const uLng = pos.coords.longitude;
          let nearest = null;
          let minKm = Infinity;
          options.forEach(function (o) {
            if (!isNaN(o.lat) && !isNaN(o.lng)) {
              const d = haversineKm(uLat, uLng, o.lat, o.lng);
              if (d < minKm) { minKm = d; nearest = o; }
            }
          });
          if (!nearest || minKm > 50) {
            showStatus('You appear to be outside Cebu City. Please type your barangay instead.', true);
            showStep('type');
            return;
          }
          applyBarangay(nearest);
        },
        function () {
          showStatus('Location permission was denied. Please type your barangay instead.', true);
          showStep('type');
        },
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
      );
    });
  }

  /* ========================================================================
     2. Auto-upgrade every <select data-kl-searchable-brgy> into a search box
     ======================================================================== */
  const searchableSelects = document.querySelectorAll('select[data-kl-searchable-brgy]');
  searchableSelects.forEach(function (selectEl, idx) {
    const listId = 'kl-brgy-search-list-' + idx;
    const datalist = document.createElement('datalist');
    datalist.id = listId;

    const mapByLabel = {};
    const mapByVal = {};
    Array.from(selectEl.options).forEach(function (opt) {
      const label = opt.text.trim();
      const dlOpt = document.createElement('option');
      dlOpt.value = label;
      datalist.appendChild(dlOpt);
      mapByLabel[label.toLowerCase()] = opt.value;
      mapByVal[opt.value] = label;
    });

    const searchInput = document.createElement('input');
    searchInput.type = 'search';
    searchInput.className = 'kl-input';
    searchInput.setAttribute('list', listId);
    searchInput.setAttribute('autocomplete', 'off');
    searchInput.placeholder = selectEl.getAttribute('data-placeholder') || 'Search barangay...';
    searchInput.setAttribute('aria-label', 'Search barangay');
    searchInput.value = mapByVal[selectEl.value] || '';

    // Hide the raw <select>, keep its exact id/name/value/onchange working
    selectEl.hidden = true;
    selectEl.insertAdjacentElement('afterend', searchInput);
    searchInput.insertAdjacentElement('afterend', datalist);

    function syncFromInput() {
      const q = (searchInput.value || '').trim().toLowerCase();
      if (Object.prototype.hasOwnProperty.call(mapByLabel, q)) {
        const nextVal = mapByLabel[q];
        if (selectEl.value !== nextVal) {
          selectEl.value = nextVal;
          selectEl.dispatchEvent(new Event('change', { bubbles: true }));
        }
      }
    }

    searchInput.addEventListener('input', syncFromInput);
    searchInput.addEventListener('change', syncFromInput);
    // Clear on focus if user wants to type fresh, restore on blur if invalid
    searchInput.addEventListener('blur', function () {
      const q = (searchInput.value || '').trim().toLowerCase();
      if (!Object.prototype.hasOwnProperty.call(mapByLabel, q)) {
        searchInput.value = mapByVal[selectEl.value] || '';
      }
    });

    // Re-sync when modals open (e.g., Community Edit Post modal sets #kl-edit-brgy.val())
    document.addEventListener('shown.bs.modal', function () {
      searchInput.value = mapByVal[selectEl.value] || '';
    });
  });
})();