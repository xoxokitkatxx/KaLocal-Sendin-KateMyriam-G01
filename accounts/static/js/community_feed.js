(function ($) {
  'use strict';
  if (!$ || !window.bootstrap) return;

  document.documentElement.classList.add('kl-feed-snap');

  const postModalEl = document.getElementById('createPostModal');
  const pinModalEl = document.getElementById('postPinModal');
  const discardModalEl = document.getElementById('discardPostModal');
  if (!postModalEl) return;

  const postModal = window.bootstrap.Modal.getOrCreateInstance(postModalEl);
  const pinModal = pinModalEl ? window.bootstrap.Modal.getOrCreateInstance(pinModalEl) : null;
  const discardModal = discardModalEl ? window.bootstrap.Modal.getOrCreateInstance(discardModalEl) : null;

  const $textarea = $('#kl-post-textarea');
  const $fileInput = $('#kl-post-images');
  const $previewStrip = $('#kl-preview-strip');
  const $submitBtn = $('#kl-post-submit-btn');
  const $latInput = $('#kl-post-lat');
  const $lngInput = $('#kl-post-lng');
  const $pinStatus = $('#kl-post-pin-status span');
  const $postError = $('#kl-post-error');

  let selectedFiles = [];
  let pinMap = null;
  let pinMarker = null;
  let tempPin = null;

  function syncFileInput() {
    const dt = new DataTransfer();
    selectedFiles.forEach(function (f) { dt.items.add(f); });
    $fileInput[0].files = dt.files;
  }

  function updateSubmitState() {
    const hasContent = $.trim($textarea.val()).length > 0 || selectedFiles.length > 0;
    $submitBtn.prop('disabled', !hasContent);
  }

  function hasDraftChanges() {
    return (
      $.trim($textarea.val()).length > 0 ||
      selectedFiles.length > 0 ||
      Boolean($latInput.val()) ||
      Boolean($('#kl-post-price').val()) ||
      Boolean($('#kl-post-cat').val())
    );
  }

  function renderPreviews() {
    $previewStrip.empty();
    selectedFiles.forEach(function (file, idx) {
      const url = URL.createObjectURL(file);
      const $item = $('<div class="kl-preview-item"></div>');
      const $img = $('<img>').attr('src', url).attr('alt', file.name);
      const $rm = $('<button type="button" class="kl-preview-remove" aria-label="Remove photo">&times;</button>');
      $rm.on('click', function () {
        URL.revokeObjectURL(url);
        selectedFiles.splice(idx, 1);
        syncFileInput();
        renderPreviews();
        updateSubmitState();
      });
      $item.append($img, $rm);
      $previewStrip.append($item);
    });
  }

  function resetComposerForm() {
    $('#kl-create-post-form')[0].reset();
    $textarea.css('height', 'auto');
    selectedFiles = [];
    syncFileInput();
    renderPreviews();
    $latInput.val('');
    $lngInput.val('');
    $pinStatus.text('No location pinned');
    $postError.prop('hidden', true).text('');
    updateSubmitState();
  }

  // Open composer modal
  $('#kl-open-composer').on('click', function () {
    postModal.show();
    window.setTimeout(function () { $textarea.trigger('focus'); }, 200);
  });
  $('#kl-open-composer-photo').on('click', function () {
    postModal.show();
    window.setTimeout(function () { $fileInput.trigger('click'); }, 220);
  });

  // Auto-grow textarea
  $textarea.on('input', function () {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 240) + 'px';
    updateSubmitState();
  });

  // Photo picker (max 4 images)
  $('#kl-add-photo-btn').on('click', function () { $fileInput.trigger('click'); });
  $fileInput.on('change', function () {
    const incoming = Array.from(this.files || []);
    incoming.forEach(function (file) {
      if (selectedFiles.length < 4 && file.type.indexOf('image/') === 0) {
        selectedFiles.push(file);
      }
    });
    syncFileInput();
    renderPreviews();
    updateSubmitState();
  });

  // Discard guard on X, backdrop click, or Esc
  function requestClosePostModal() {
    if (hasDraftChanges() && discardModal) {
      discardModal.show();
    } else {
      postModal.hide();
    }
  }
  $('#kl-post-close-btn').on('click', requestClosePostModal);
  $(postModalEl).on('click', function (e) {
    if (e.target === postModalEl) requestClosePostModal();
  });
  $(document).on('keydown', function (e) {
    if (e.key === 'Escape' && postModalEl.classList.contains('show')) {
      if (pinModalEl && pinModalEl.classList.contains('show')) return;
      if (discardModalEl && discardModalEl.classList.contains('show')) return;
      e.preventDefault();
      requestClosePostModal();
    }
  });
  $('#kl-confirm-discard').on('click', function () {
    if (discardModal) discardModal.hide();
    resetComposerForm();
    postModal.hide();
  });

  // Pin Location modal (stacked above Create Post)
  function placePin(lat, lng, recenter) {
    if (!pinMap) return;
    const rLat = Math.round(lat * 1000) / 1000;
    const rLng = Math.round(lng * 1000) / 1000;
    tempPin = { lat: rLat, lng: rLng };
    const icon = window.L.divIcon({
      className: '',
      html: '<div class="kl-pin" aria-hidden="true"></div>',
      iconSize: [34, 42],
      iconAnchor: [17, 40],
    });
    if (pinMarker) {
      pinMarker.setLatLng([rLat, rLng]);
    } else {
      pinMarker = window.L.marker([rLat, rLng], { icon: icon }).addTo(pinMap);
    }
    if (recenter) pinMap.setView([rLat, rLng], 15, { animate: true });
  }

  $('#kl-add-pin-btn').on('click', function () {
    if (pinModal) pinModal.show();
  });

  if (pinModalEl) {
    pinModalEl.addEventListener('shown.bs.modal', function () {
      if (!window.L) return;
      if (pinMap) { pinMap.remove(); pinMap = null; }
      const dLat = parseFloat($(pinModalEl).data('defaultLat')) || 10.3157;
      const dLng = parseFloat($(pinModalEl).data('defaultLng')) || 123.8854;
      const curLat = parseFloat($latInput.val());
      const curLng = parseFloat($lngInput.val());
      const hasExisting = !isNaN(curLat) && !isNaN(curLng);
      const center = hasExisting ? [curLat, curLng] : [dLat, dLng];

      pinMap = window.L.map('kl-post-pin-map').setView(center, 14);
      window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
      }).addTo(pinMap);
      pinMarker = null;
      if (hasExisting) placePin(curLat, curLng, false);

      pinMap.on('click', function (e) { placePin(e.latlng.lat, e.latlng.lng, false); });
      pinMap.invalidateSize();
    });

    pinModalEl.addEventListener('hidden.bs.modal', function () {
      if (pinMap) { pinMap.remove(); pinMap = null; pinMarker = null; }
      $('#kl-post-pin-alert').prop('hidden', true).text('');
    });
  }

  $('#kl-post-pin-live').on('click', function () {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      function (pos) { placePin(pos.coords.latitude, pos.coords.longitude, true); },
      function () { $('#kl-post-pin-alert').text('Could not access live location. Click the map instead.').prop('hidden', false); },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  });

  $('#kl-post-pin-clear').on('click', function () {
    tempPin = null;
    $latInput.val('');
    $lngInput.val('');
    $pinStatus.text('No location pinned');
    if (pinMarker && pinMap) { pinMap.removeLayer(pinMarker); pinMarker = null; }
  });

  $('#kl-post-pin-save').on('click', function () {
    if (tempPin) {
      $latInput.val(tempPin.lat.toFixed(3));
      $lngInput.val(tempPin.lng.toFixed(3));
      $pinStatus.text('Approximate area pinned (~110 m)');
    }
    if (pinModal) pinModal.hide();
  });

  // AJAX Boost toggle
  $(document).on('click', '.kl-boost-btn', function () {
    const $btn = $(this);
    const url = $btn.data('boostUrl');
    const csrf = $('#kl-feed-csrf').val();
    $.ajax({
      url: url,
      method: 'POST',
      data: { csrfmiddlewaretoken: csrf },
      headers: { 'X-CSRFToken': csrf },
    }).done(function (res) {
      $btn.toggleClass('is-boosted', Boolean(res.boosted));
      $btn.attr('aria-pressed', res.boosted ? 'true' : 'false');
      $btn.find('.kl-boost-count').text(res.count);
    });
  });

  // Auto-submit sidebar dropdown filters
  $('#kl-feed-filters select').on('change', function () {
    $('#kl-feed-filters').trigger('submit');
  });

  // Back-to-top button via IntersectionObserver on #composer
  const composerEl = document.getElementById('composer');
  const backBtn = document.getElementById('kl-back-to-top');
  if (composerEl && backBtn && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver(
      function (entries) {
        backBtn.hidden = entries[0].isIntersecting;
      },
      { rootMargin: '-80px 0px 0px 0px' }
    );
    io.observe(composerEl);
    $(backBtn).on('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }
})(window.jQuery);