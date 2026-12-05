(function ($) {
  'use strict';

  if (!$ || !window.bootstrap) {
    return;
  }

  const modalEl = document.getElementById('locationModal');
  if (!modalEl) {
    return;
  }

  const $modal = $(modalEl);
  const nearbyUrl = $modal.data('nearbyUrl');
  const pinUrl = $modal.data('pinUrl');
  const userRole = String($modal.data('userRole') || 'CONSUMER');
  const defaultLat = parseFloat($modal.data('defaultLat')) || 10.3297;
  const defaultLng = parseFloat($modal.data('defaultLng')) || 123.9072;

  const $status = $('#kl-lm-status');
  const $typeInput = $('#kl-lm-barangay-input');
  const $typeError = $('#kl-lm-type-error');
  const $mapSubtitle = $('#kl-lm-map-subtitle');
  const $radiusSlider = $('#kl-lm-radius-slider');
  const $radiusValue = $('#kl-lm-radius-value');
  const $vendorList = $('#kl-lm-vendor-list');

  const $sidebarRadius = $('#kl-within');
  const $sidebarRadiusVal = $('#kl-within-value');
  const $headerRadiusBadge = $('#kl-header-radius-badge');

  let nearbyMap = null;
  let pinMap = null;
  let pinMarker = null;
  let selectedPinCoords = null;
  let isModalShown = false;
  let pendingMapData = null;
  let pendingPinInit = false;
  let lastQuery = null; // In-memory only; never stored in DB/cookies/localStorage
  let vendorMarkers = {};

  function escapeHtml(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getCsrfToken() {
    return $('#kl-lm-csrf').val() || '';
  }

  function clampRadius(val) {
    const n = parseInt(val, 10);
    if (isNaN(n) || n < 1) return 1;
    if (n > 10) return 10;
    return n;
  }

  function getRadius() {
    const saved = window.sessionStorage.getItem('kl_radius');
    if (saved) return clampRadius(saved);
    return clampRadius($sidebarRadius.val() || 2);
  }

  function syncRadiusUI(radius) {
    const r = clampRadius(radius);
    window.sessionStorage.setItem('kl_radius', String(r));
    if ($radiusSlider.length) $radiusSlider.val(r);
    if ($radiusValue.length) $radiusValue.text(r + ' km');
    if ($sidebarRadius.length) $sidebarRadius.val(r);
    if ($sidebarRadiusVal.length) $sidebarRadiusVal.text(r + ' km');
    if ($headerRadiusBadge.length) $headerRadiusBadge.text('Within ' + r + ' km');
  }

  function setStatus(message, isError) {
    if (!message) {
      $status.prop('hidden', true).text('').removeClass('kl-note--error');
      return;
    }
    $status
      .text(message)
      .toggleClass('kl-note--error', Boolean(isError))
      .prop('hidden', false);
  }

  function showStep(name) {
    $modal.find('[data-lm-step]').prop('hidden', true);
    $modal.find('[data-lm-step="' + name + '"]').prop('hidden', false);
    if (name !== 'type') {
      $typeError.prop('hidden', true);
    }
  }

  function destroyMaps() {
    if (nearbyMap) {
      nearbyMap.remove();
      nearbyMap = null;
    }
    if (pinMap) {
      pinMap.remove();
      pinMap = null;
    }
    pinMarker = null;
    vendorMarkers = {};
    pendingMapData = null;
    pendingPinInit = false;
  }

  function findMatchingBarangay(rawValue) {
    const target = $.trim(rawValue).toLowerCase();
    if (!target) return null;
    let matched = null;
    $('#kl-barangay-datalist option').each(function () {
      const val = String($(this).val() || '');
      if (val.toLowerCase() === target) {
        matched = val;
        return false;
      }
    });
    return matched;
  }

  function renderList(data) {
    $vendorList.empty();
    const vendors = data.vendors || [];
    if (!vendors.length) {
      const noun = userRole === 'VENDOR' ? 'fellow vendors' : 'vendors';
      $vendorList.append(
        $('<p style="margin:14px 0;font-weight:700;opacity:.8;font-size:14px"></p>').text(
          'No ' + noun + ' within ' + data.radius_km + ' km. Try a larger radius.'
        )
      );
      return;
    }

    vendors.forEach(function (v, idx) {
      const rankNum = idx + 1;
      const $row = $('<button type="button" class="kl-lm-row"></button>').attr('data-vendor-id', v.id);
      const $dot = $('<span class="kl-vdot" aria-hidden="true"></span>').text(rankNum);
      const $info = $('<div style="flex:1;min-width:0"></div>');
      $info.append(
        $('<div style="font-weight:800;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"></div>').text(v.name)
      );
      $info.append(
        $('<div style="font-size:12px;opacity:.75"></div>').text(v.category + ' · ' + v.barangay)
      );
      const $dist = $('<span style="font-weight:800;font-size:14px;color:var(--red);flex:none"></span>').text(
        Number(v.distance_km).toFixed(1) + ' km'
      );

      $row.append($dot, $info, $dist);
      $row.on('click', function () {
        const marker = vendorMarkers[v.id];
        if (nearbyMap && marker) {
          nearbyMap.setView(marker.getLatLng(), Math.max(nearbyMap.getZoom(), 15), { animate: true });
          marker.openPopup();
        }
      });
      $vendorList.append($row);
    });
  }

  function renderMap(data) {
    if (!window.L) return;
    if (!isModalShown) {
      pendingMapData = data;
      return;
    }

    if (nearbyMap) {
      nearbyMap.remove();
      nearbyMap = null;
    }
    vendorMarkers = {};

    const center = [data.center.lat, data.center.lng];
    nearbyMap = window.L.map('kl-lm-leaflet', { scrollWheelZoom: true }).setView(center, 14);
    window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(nearbyMap);

    // Dashed blue search radius circle
    const radiusCircle = window.L.circle(center, {
      radius: data.radius_km * 1000,
      color: '#1E3F9A',
      weight: 2,
      dashArray: '6 6',
      fillColor: '#1E3F9A',
      fillOpacity: 0.1,
    }).addTo(nearbyMap);

    // User location red drop pin
    const userIcon = window.L.divIcon({
      className: '',
      html: '<div class="kl-pin" aria-hidden="true"></div>',
      iconSize: [34, 42],
      iconAnchor: [17, 40],
      popupAnchor: [0, -36],
    });
    window.L.marker(center, { icon: userIcon })
      .addTo(nearbyMap)
      .bindPopup('<strong>' + escapeHtml(data.center.label) + '</strong>');

    const bounds = radiusCircle.getBounds();

    // Numbered yellow vendor dots
    (data.vendors || []).forEach(function (v, idx) {
      const rankNum = idx + 1;
      const vIcon = window.L.divIcon({
        className: '',
        html: '<div class="kl-vdot" aria-hidden="true">' + rankNum + '</div>',
        iconSize: [30, 30],
        iconAnchor: [15, 15],
        popupAnchor: [0, -14],
      });

      const popupHtml =
        '<div style="font-family:Nunito,sans-serif;min-width:170px">' +
          '<div style="font-weight:800;font-size:15px;margin-bottom:2px">' + escapeHtml(v.name) + '</div>' +
          '<div style="font-size:12px;opacity:.8;margin-bottom:4px">' +
            escapeHtml(v.category) + ' &middot; ' + escapeHtml(Number(v.distance_km).toFixed(1)) + ' km' +
          '</div>' +
          '<a href="' + escapeHtml(v.profile_url) + '" style="font-weight:800;color:#1E3F9A">View Profile &rarr;</a>' +
        '</div>';

      const marker = window.L.marker([v.lat, v.lng], { icon: vIcon })
        .addTo(nearbyMap)
        .bindPopup(popupHtml);
      vendorMarkers[v.id] = marker;
      bounds.extend([v.lat, v.lng]);
    });

    nearbyMap.invalidateSize();
    nearbyMap.fitBounds(bounds, { padding: [24, 24], maxZoom: 16 });
  }

  function fetchNearby(query) {
    lastQuery = query;
    const payload = $.extend({}, query, {
      radius_km: getRadius(),
      csrfmiddlewaretoken: getCsrfToken(),
    });

    setStatus('Finding nearby vendors...', false);

    $.ajax({
      url: nearbyUrl,
      method: 'POST',
      data: payload,
      headers: { 'X-CSRFToken': getCsrfToken() },
    })
      .done(function (data) {
        setStatus('');
        syncRadiusUI(data.radius_km);

        if (query.mode === 'live') {
          $mapSubtitle.text('Live location · approximate, used once and not tracked');
        } else {
          $mapSubtitle.empty()
            .append(document.createTextNode('Showing your typed location: '))
            .append($('<strong></strong>').text(data.center.label + ', Cebu City'));
        }

        showStep('map');
        renderList(data);
        renderMap(data);
      })
      .fail(function (xhr) {
        let msg = 'Could not load nearby vendors. Please try again.';
        if (xhr.responseJSON && xhr.responseJSON.error) {
          msg = xhr.responseJSON.error;
        }
        setStatus(msg, true);
        if (query.mode === 'live') {
          window.sessionStorage.removeItem('kl_loc_mode');
          showStep('type');
        }
      });
  }

  function startLive() {
    setStatus('');
    if (!navigator.geolocation) {
      setStatus('We couldn\u2019t get your location. You can type it in instead.', true);
      showStep('type');
      return;
    }

    setStatus('Requesting your approximate location once (not tracked)...', false);

    navigator.geolocation.getCurrentPosition(
      function (pos) {
        // Round to 3 decimals (~110 m) before sending; never stored
        const lat = Math.round(pos.coords.latitude * 1000) / 1000;
        const lng = Math.round(pos.coords.longitude * 1000) / 1000;
        window.sessionStorage.setItem('kl_loc_mode', 'live');
        fetchNearby({ mode: 'live', lat: lat, lng: lng });
      },
      function () {
        window.sessionStorage.removeItem('kl_loc_mode');
        setStatus('We couldn\u2019t get your location. You can type it in instead.', true);
        showStep('type');
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  }

  function startTyped() {
    setStatus('');
    const matched = findMatchingBarangay($typeInput.val());
    if (!matched) {
      $typeError.prop('hidden', false);
      $typeInput.trigger('focus');
      return;
    }
    $typeError.prop('hidden', true);
    window.sessionStorage.setItem('kl_loc_mode', 'typed');
    fetchNearby({ mode: 'typed', barangay: matched });
  }

    let pinIconRef = null;

  function placePin(rawLat, rawLng, recenter) {
    if (!pinMap || !pinIconRef) return;
    const rLat = Math.round(rawLat * 1000) / 1000;
    const rLng = Math.round(rawLng * 1000) / 1000;
    selectedPinCoords = { lat: rLat, lng: rLng };

    if (pinMarker) {
      pinMarker.setLatLng([rLat, rLng]);
    } else {
      pinMarker = window.L.marker([rLat, rLng], { icon: pinIconRef }).addTo(pinMap);
    }
    if (recenter) {
      pinMap.setView([rLat, rLng], 15, { animate: true });
    }
  }

  function locateForPin() {
    if (!navigator.geolocation) {
      setStatus('Geolocation is not supported here. Click anywhere on the map to place your pin.', true);
      return;
    }
    setStatus('Finding your approximate area once (not tracked)...', false);
    navigator.geolocation.getCurrentPosition(
      function (pos) {
        if (!pinMap) return;
        placePin(pos.coords.latitude, pos.coords.longitude, true);
        setStatus(
          'Centered on your approximate current area (~110 m). Click the map to adjust, or click "Save approximate pin".',
          false
        );
      },
      function () {
        setStatus('Could not access live location. Click anywhere on the map to place your store pin manually.', false);
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  }

  function initPinMap() {
    if (!window.L || !document.getElementById('kl-lm-pin-leaflet')) return;
    if (!isModalShown) {
      pendingPinInit = true;
      return;
    }
    if (pinMap) {
      pinMap.remove();
      pinMap = null;
    }

    const pLat = parseFloat($modal.attr('data-pinned-lat'));
    const pLng = parseFloat($modal.attr('data-pinned-lng'));
    const hasPin = !isNaN(pLat) && !isNaN(pLng);
    const startCenter = hasPin ? [pLat, pLng] : [defaultLat, defaultLng];
    selectedPinCoords = hasPin ? { lat: pLat, lng: pLng } : null;

    pinMap = window.L.map('kl-lm-pin-leaflet', { scrollWheelZoom: true }).setView(startCenter, 15);
    window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(pinMap);

    pinIconRef = window.L.divIcon({
      className: '',
      html: '<div class="kl-pin" aria-hidden="true"></div>',
      iconSize: [34, 42],
      iconAnchor: [17, 40],
    });

    if (hasPin) {
      pinMarker = window.L.marker(startCenter, { icon: pinIconRef }).addTo(pinMap);
    }

    pinMap.on('click', function (e) {
      placePin(e.latlng.lat, e.latlng.lng, false);
      setStatus('Approximate area selected. Click "Save approximate pin" to confirm.', false);
    });

    pinMap.invalidateSize();

    // If the vendor has no saved pin yet, jump straight to their one-time approximate area
    if (!hasPin) {
      locateForPin();
    }
  }

  // Initialize shared 1-10 km radius on page load
  syncRadiusUI(getRadius());

  // Sidebar radius slider keeps sessionStorage + header badge in sync
  $sidebarRadius.on('input change', function () {
    syncRadiusUI($(this).val());
  });

  // Modal radius slider: live label update on drag, refetch on release
  $radiusSlider.on('input', function () {
    syncRadiusUI($(this).val());
  });
  $radiusSlider.on('change', function () {
    syncRadiusUI($(this).val());
    if (lastQuery) {
      fetchNearby(lastQuery);
    }
  });

  // Open modal triggers on Dashboard & Sidebar
  $(document).on('click', '[data-kl-location]', function () {
    const action = $(this).data('klLocation');
    const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
    setStatus('');

    if (action === 'live') {
      showStep('map');
      modal.show();
      startLive();
    } else if (action === 'pin') {
      showStep('pin');
      modal.show();
      initPinMap();
    } else {
      // View Location button: jump straight to live map if already chosen in this session
      if (window.sessionStorage.getItem('kl_loc_mode') === 'live') {
        showStep('map');
        modal.show();
        startLive();
      } else {
        showStep('choose');
        modal.show();
      }
    }
  });

  // Internal modal step buttons
  $modal.on('click', '[data-lm-action]', function () {
    const action = $(this).data('lmAction');
    setStatus('');
    if (action === 'live') {
      startLive();
    } else if (action === 'type') {
      showStep('type');
      $typeInput.trigger('focus');
    } else if (action === 'choose') {
      showStep('choose');
    }
  });

  $('#kl-lm-show-map').on('click', startTyped);
  $typeInput.on('keydown', function (e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      startTyped();
    }
  });

  // Vendor Pin Save / Clear handlers
  $('#kl-lm-pin-save').on('click', function () {
    if (!selectedPinCoords) {
      setStatus('Click on the map first to choose your approximate store area.', true);
      return;
    }
    $.ajax({
      url: pinUrl,
      method: 'POST',
      data: {
        lat: selectedPinCoords.lat,
        lng: selectedPinCoords.lng,
        csrfmiddlewaretoken: getCsrfToken(),
      },
      headers: { 'X-CSRFToken': getCsrfToken() },
    })
      .done(function (res) {
        $modal.attr('data-pinned-lat', res.lat).attr('data-pinned-lng', res.lng);
        setStatus(res.message || 'Approximate store area saved.', false);
        $('#kl-sidebar-pin-btn').html('Store area pinned &#10003;');
      })
      .fail(function (xhr) {
        const msg = (xhr.responseJSON && xhr.responseJSON.error) || 'Could not save store pin.';
        setStatus(msg, true);
      });
  });

  $('#kl-lm-pin-locate').on('click', locateForPin);

  $('#kl-lm-pin-clear').on('click', function () {
    $.ajax({
      url: pinUrl,
      method: 'POST',
      data: { action: 'clear', csrfmiddlewaretoken: getCsrfToken() },
      headers: { 'X-CSRFToken': getCsrfToken() },
    })
      .done(function (res) {
        selectedPinCoords = null;
        $modal.attr('data-pinned-lat', '').attr('data-pinned-lng', '');
        if (pinMarker && pinMap) {
          pinMap.removeLayer(pinMarker);
          pinMarker = null;
        }
        setStatus(res.message || 'Store pin cleared.', false);
        $('#kl-sidebar-pin-btn').text('Pin My Store Area');
      })
      .fail(function () {
        setStatus('Could not clear store pin.', true);
      });
  });

  // Bootstrap modal lifecycle: initialize Leaflet only after modal is visible; destroy on close
  modalEl.addEventListener('shown.bs.modal', function () {
    isModalShown = true;
    if (pendingMapData) {
      const data = pendingMapData;
      pendingMapData = null;
      renderMap(data);
    } else if (nearbyMap) {
      nearbyMap.invalidateSize();
    }
    if (pendingPinInit) {
      pendingPinInit = false;
      initPinMap();
    } else if (pinMap) {
      pinMap.invalidateSize();
    }
  });

  modalEl.addEventListener('hidden.bs.modal', function () {
    isModalShown = false;
    destroyMaps();
    setStatus('');
  });
})(window.jQuery);