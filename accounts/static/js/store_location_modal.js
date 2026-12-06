(function ($) {
  'use strict';
  if (!$ || !window.bootstrap) return;

  const modalEl = document.getElementById('storeLocationModal');
  const chooseEl = document.getElementById('storeChooseLocModal');
  if (!modalEl) return;

  const $modal = $(modalEl);
  const storeModal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
  const chooseModal = chooseEl ? window.bootstrap.Modal.getOrCreateInstance(chooseEl) : null;
  const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let map = null;
  let layerGroup = null;
  let currentStore = null;
  let currentYou = null; // { lat, lng, label } — in memory only
  let isShown = false;
  let lastTrigger = null;

  function escapeHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function haversineKm(lat1, lng1, lat2, lng2) {
    const R = 6371.0088;
    const toRad = function (d) { return (d * Math.PI) / 180; };
    const dLat = toRad(lat2 - lat1);
    const dLng = toRad(lng2 - lng1);
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return R * 2 * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  function ensureMap() {
    if (!window.L) return false;
    if (!map) {
      map = window.L.map('kl-sl-map', { scrollWheelZoom: true }).setView([10.3157, 123.8854], 14);
      window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
      }).addTo(map);
      layerGroup = window.L.layerGroup().addTo(map);
    }
    return true;
  }

  function drawScene() {
    if (!currentStore || currentStore.lat === null || currentStore.lng === null) return;
    if (!isShown || !ensureMap()) return;

    layerGroup.clearLayers();
    const storeLatLng = [currentStore.lat, currentStore.lng];

    // Store marker (yellow 36px circle + navy border + bag SVG + label)
    const bagSvg =
      '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0B2A6F" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">' +
        '<path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><line x1="3" y1="6" x2="21" y2="6"/><path d="M16 10a4 4 0 0 1-8 0"/>' +
      '</svg>';
    const storeIcon = window.L.divIcon({
      className: '',
      html: '<div class="kl-sl-marker-wrap"><span class="kl-sl-label">' + escapeHtml(currentStore.name) + '</span><span class="kl-sl-store-dot">' + bagSvg + '</span></div>',
      iconSize: [140, 64],
      iconAnchor: [70, 46],
    });
    window.L.marker(storeLatLng, { icon: storeIcon, title: currentStore.name }).addTo(layerGroup);

    if (currentYou) {
      const youLatLng = [currentYou.lat, currentYou.lng];
      const distKm = haversineKm(currentYou.lat, currentYou.lng, currentStore.lat, currentStore.lng);
      const distText = distKm.toFixed(1) + ' km';

      $('#kl-sl-dist-val').text(distText);
      $('#kl-sl-dist-sub').text('from ' + currentYou.label);
      $('#kl-sl-you-label').text(currentYou.label);

      const youIcon = window.L.divIcon({
        className: '',
        html: '<div class="kl-sl-marker-wrap"><span class="kl-sl-label">You</span><div class="kl-pin"></div></div>',
        iconSize: [64, 68],
        iconAnchor: [32, 66],
      });
      window.L.marker(youLatLng, { icon: youIcon, title: 'You' }).addTo(layerGroup);

      // Dashed blue polyline + midpoint distance pill
      window.L.polyline([youLatLng, storeLatLng], { color: '#1E3F9A', weight: 3, dashArray: '7 6' }).addTo(layerGroup);
      const midLatLng = [(youLatLng[0] + storeLatLng[0]) / 2, (youLatLng[1] + storeLatLng[1]) / 2];
      const midIcon = window.L.divIcon({
        className: '',
        html: '<span class="kl-sl-mid-pill">' + escapeHtml(distText) + '</span>',
        iconSize: [72, 26],
        iconAnchor: [36, 13],
      });
      window.L.marker(midLatLng, { icon: midIcon, interactive: false }).addTo(layerGroup);

      map.invalidateSize();
      if (youLatLng[0] === storeLatLng[0] && youLatLng[1] === storeLatLng[1]) {
        map.setView(storeLatLng, 16, { animate: !reducedMotion });
      } else {
        map.fitBounds([youLatLng, storeLatLng], { padding: [60, 60], animate: !reducedMotion });
      }
    } else {
      $('#kl-sl-dist-val').text('Distance unavailable').css('font-size', '24px');
      $('#kl-sl-dist-sub').text('Allow location access or choose your barangay to see the distance.');
      $('#kl-sl-you-label').text('Location not set');
      map.invalidateSize();
      map.setView(storeLatLng, 15, { animate: !reducedMotion });
    }
  }

  function populateStoreCard(store) {
    $('#kl-sl-store-name').text(store.name);
    $('#kl-sl-store-cat').attr('class', store.category_class || 'kl-tag').text(store.category);
    $('#kl-sl-store-brgy').text(store.barangay + ', ' + store.city);
    $('#kl-sl-profile-btn').attr('href', store.profile_url);

    const $pic = $('#kl-sl-store-pic').attr('class', 'kl-sl-store-pic ' + (store.color_class || ''));
    if (store.photo) {
      $pic.html('<img src="' + escapeHtml(store.photo) + '" alt="' + escapeHtml(store.name) + '">');
    } else {
      $pic.text(store.initial || 'K');
    }
  }

  function requestLiveLocation(onDone) {
    $('#kl-sl-dist-val').css('font-size', '40px');
    if (!navigator.geolocation) {
      useSavedBarangayFallback();
      if (onDone) onDone();
      return;
    }
    navigator.geolocation.getCurrentPosition(
      function (pos) {
        currentYou = {
          lat: Math.round(pos.coords.latitude * 1000) / 1000,
          lng: Math.round(pos.coords.longitude * 1000) / 1000,
          label: 'your approximate location',
        };
        if (onDone) onDone();
      },
      function () {
        useSavedBarangayFallback();
        if (onDone) onDone();
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  }

  function useSavedBarangayFallback() {
    const bLat = parseFloat($modal.attr('data-user-brgy-lat'));
    const bLng = parseFloat($modal.attr('data-user-brgy-lng'));
    const bName = $modal.attr('data-user-brgy-name');
    if (!isNaN(bLat) && !isNaN(bLng)) {
      currentYou = { lat: Math.round(bLat * 1000) / 1000, lng: Math.round(bLng * 1000) / 1000, label: bName + ' (saved barangay)' };
    } else {
      currentYou = null;
    }
  }

  // Trigger from any "View Location" button
  $(document).on('click', '.kl-view-store-loc-btn', function () {
    lastTrigger = this;
    const url = $(this).data('locationUrl');
    const hideProfile = String($(this).data('hideProfileBtn')) === '1';

    $('#kl-sl-profile-btn').prop('hidden', hideProfile);
    $('#kl-sl-empty, #kl-sl-content').prop('hidden', true);
    $('#kl-sl-loading').prop('hidden', false);
    storeModal.show();

    $.getJSON(url).done(function (store) {
      currentStore = store;
      if (store.profile_url) {
        $('#kl-sl-profile-btn').attr('href', store.profile_url);
      }
      if (store.lat === null || store.lng === null) {
        $('#kl-sl-loading').prop('hidden', true);
        $('#kl-sl-empty').prop('hidden', false);
        return;
      }
      populateStoreCard(store);
      requestLiveLocation(function () {
        $('#kl-sl-loading').prop('hidden', true);
        $('#kl-sl-content').prop('hidden', false);
        drawScene();
      });
    });
  });

  // "Get my location" -> stacked choose/type modal
  $('#kl-sl-get-loc-btn').on('click', function () {
    $('#kl-sl-choose-view').prop('hidden', false);
    $('#kl-sl-type-view').prop('hidden', true);
    if (chooseModal) chooseModal.show();
  });

  $('#kl-sl-use-live').on('click', function () {
    if (chooseModal) chooseModal.hide();
    requestLiveLocation(drawScene);
  });

  $('#kl-sl-open-type').on('click', function () {
    $('#kl-sl-choose-view').prop('hidden', true);
    $('#kl-sl-type-view').prop('hidden', false);
  });

  $('#kl-sl-type-back').on('click', function () {
    $('#kl-sl-type-view').prop('hidden', true);
    $('#kl-sl-choose-view').prop('hidden', false);
  });

function applyTypedBarangay() {
    const raw = $.trim($('#kl-sl-brgy-input').val()).toLowerCase();
    let matchedOpt = null;
    $('#kl-sl-brgy-datalist option').each(function () {
      if (String($(this).val() || '').toLowerCase() === raw) {
        matchedOpt = $(this);
        return false;
      }
    });

    if (!matchedOpt) {
      $('#kl-sl-type-error').prop('hidden', false);
      $('#kl-sl-brgy-input').trigger('focus');
      return;
    }

    $('#kl-sl-type-error').prop('hidden', true);
    const lat = parseFloat(matchedOpt.data('lat'));
    const lng = parseFloat(matchedOpt.data('lng'));
    if (!isNaN(lat) && !isNaN(lng)) {
      currentYou = {
        lat: Math.round(lat * 1000) / 1000,
        lng: Math.round(lng * 1000) / 1000,
        label: matchedOpt.val(),
      };
      $('#kl-sl-dist-val').css('font-size', '40px');
    }
    if (chooseModal) chooseModal.hide();
    drawScene();
  }

  $('#kl-sl-type-apply').on('click', applyTypedBarangay);
  $('#kl-sl-brgy-input').on('keydown', function (e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      applyTypedBarangay();
    }
  });

  // Keep stacked backdrops ordered cleanly above #vendorModal
  modalEl.addEventListener('shown.bs.modal', function () {
    isShown = true;
    const backdrops = document.querySelectorAll('.modal-backdrop');
    if (backdrops.length > 1) backdrops[backdrops.length - 1].style.zIndex = '1060';
    drawScene();
  });

  modalEl.addEventListener('hidden.bs.modal', function () {
    isShown = false;
    if (layerGroup) layerGroup.clearLayers();
    if (document.querySelector('.modal.show')) {
      document.body.classList.add('modal-open');
    }
    if (lastTrigger) lastTrigger.focus();
  });

  if (chooseEl) {
    chooseEl.addEventListener('shown.bs.modal', function () {
      const backdrops = document.querySelectorAll('.modal-backdrop');
      if (backdrops.length > 1) backdrops[backdrops.length - 1].style.zIndex = '1070';
    });
    chooseEl.addEventListener('hidden.bs.modal', function () {
      if (document.querySelector('.modal.show')) document.body.classList.add('modal-open');
    });
  }
})(window.jQuery);