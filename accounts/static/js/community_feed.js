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
  let pinTarget = 'create';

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
      Boolean($('#kl-post-cat').val()) ||
      Boolean($('#kl-post-product').val())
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
  // === EDIT, DELETE, INACTIVE PROMPT & BOOST-SEEN FLOW ===
  const editModalEl = document.getElementById('editPostModal');
  const deleteModalEl = document.getElementById('deletePostModal');
  const inactiveModalEl = document.getElementById('inactivePostModal');
  const editModal = editModalEl ? window.bootstrap.Modal.getOrCreateInstance(editModalEl) : null;
  const deleteModal = deleteModalEl ? window.bootstrap.Modal.getOrCreateInstance(deleteModalEl) : null;
  const inactiveModal = inactiveModalEl ? window.bootstrap.Modal.getOrCreateInstance(inactiveModalEl) : null;

  let activeEditCard = null;
  let activeDeleteUrl = null;
  let activeDeleteCard = null;
  let editExistingImages = []; // [{id, url}]
  let editRemovedIds = [];
  let editNewFiles = [];
  let pinMode = 'create';

  function updateBoostBadges(total) {
    const count = Math.max(0, parseInt(total, 10) || 0);
    const label = count > 9 ? '9+' : String(count);
    const $nav = $('#kl-boost-badge');
    if ($nav.length) {
      $nav.text(label).attr('aria-label', count + ' new boosts on your posts').prop('hidden', count === 0);
    }
    const $side = $('.kl-side-badge');
    if ($side.length) {
      if (count === 0) $side.remove();
      else $side.text(label);
    }
  }

  function updateEditSubmitState() {
    const hasText = $.trim($('#kl-edit-textarea').val()).length > 0;
    const hasImgs = editExistingImages.length + editNewFiles.length > 0;
    $('#kl-edit-submit-btn').prop('disabled', !(hasText || hasImgs));
  }

  function renderEditPreviews() {
    const $strip = $('#kl-edit-preview-strip').empty();
    editExistingImages.forEach(function (imgObj, idx) {
      const $item = $('<div class="kl-preview-item"></div>');
      $item.append($('<img>').attr('src', imgObj.url).attr('alt', 'Existing photo'));
      const $rm = $('<button type="button" class="kl-preview-remove" aria-label="Remove photo">&times;</button>');
      $rm.on('click', function () {
        editRemovedIds.push(imgObj.id);
        editExistingImages.splice(idx, 1);
        renderEditPreviews();
        updateEditSubmitState();
      });
      $item.append($rm);
      $strip.append($item);
    });
    editNewFiles.forEach(function (file, idx) {
      const url = URL.createObjectURL(file);
      const $item = $('<div class="kl-preview-item"></div>');
      $item.append($('<img>').attr('src', url).attr('alt', file.name));
      const $rm = $('<button type="button" class="kl-preview-remove" aria-label="Remove photo">&times;</button>');
      $rm.on('click', function () {
        URL.revokeObjectURL(url);
        editNewFiles.splice(idx, 1);
        renderEditPreviews();
        updateEditSubmitState();
      });
      $item.append($rm);
      $strip.append($item);
    });
  }

  // Open Edit Modal prefilled from card
  $(document).on('click', '.kl-open-edit-btn', function () {
    const $card = $(this).closest('article.kl-post');
    activeEditCard = $card;
    editRemovedIds = [];
    editNewFiles = [];
    editExistingImages = [];
    $card.find('.kl-post-gallery img').each(function () {
      editExistingImages.push({ id: $(this).data('imgId'), url: $(this).attr('src') });
    });

    $('#kl-edit-error').prop('hidden', true).text('');
    $('#kl-edit-textarea').val($card.find('.kl-post-body').text() || '');
    $('#kl-edit-brgy').val(String($card.data('barangayId') || ''));
    $('#kl-edit-cat').val(String($card.data('category') || ''));
    $('#kl-edit-price').val($card.data('price') !== undefined ? $card.data('price') : '');
    $('#kl-edit-active').prop('checked', String($card.data('isActive')) !== '0');

    const lat = String($card.data('lat') || '');
    const lng = String($card.data('lng') || '');
    $('#kl-edit-lat').val(lat);
    $('#kl-edit-lng').val(lng);
    $('#kl-edit-pin-status span').text(lat && lng ? 'Approximate area pinned (~110 m)' : 'No location pinned');

    renderEditPreviews();
    updateEditSubmitState();
    if (editModal) editModal.show();
  });

  $('#kl-edit-textarea').on('input', function () {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 240) + 'px';
    updateEditSubmitState();
  });

  $('#kl-edit-photo-btn').on('click', function () { $('#kl-edit-images').trigger('click'); });
  $('#kl-edit-images').on('change', function () {
    Array.from(this.files || []).forEach(function (file) {
      if (editExistingImages.length + editNewFiles.length < 4 && file.type.indexOf('image/') === 0) {
        editNewFiles.push(file);
      }
    });
    this.value = '';
    renderEditPreviews();
    updateEditSubmitState();
  });

  // Share the Pin modal between Create and Edit modals
  $('#kl-add-pin-btn').on('click', function () { pinMode = 'create'; });
  $('#kl-edit-pin-btn').on('click', function () {
    pinMode = 'edit';
    if (pinModal) pinModal.show();
  });
  $('#kl-post-pin-save').on('click', function () {
    if (pinMode === 'edit' && tempPin) {
      $('#kl-edit-lat').val(tempPin.lat.toFixed(3));
      $('#kl-edit-lng').val(tempPin.lng.toFixed(3));
      $('#kl-edit-pin-status span').text('Approximate area pinned (~110 m)');
    }
  });

  // Submit Edit Post via AJAX multipart/form-data
  $('#kl-edit-post-form').on('submit', function (e) {
    e.preventDefault();
    if (!activeEditCard) return;

    const csrf = $('#kl-feed-csrf').val();
    const formData = new FormData();
    formData.append('csrfmiddlewaretoken', csrf);
    formData.append('content', $('#kl-edit-textarea').val());
    formData.append('barangay', $('#kl-edit-brgy').val());
    formData.append('category', $('#kl-edit-cat').val());
    formData.append('price', $('#kl-edit-price').val());
    formData.append('is_active', $('#kl-edit-active').is(':checked') ? '1' : '0');
    formData.append('lat', $('#kl-edit-lat').val());
    formData.append('lng', $('#kl-edit-lng').val());
    editRemovedIds.forEach(function (id) { formData.append('remove_image_ids', id); });
    editNewFiles.forEach(function (file) { formData.append('images', file); });

    $.ajax({
      url: activeEditCard.data('editUrl'),
      method: 'POST',
      data: formData,
      processData: false,
      contentType: false,
      headers: { 'X-CSRFToken': csrf, 'X-Requested-With': 'XMLHttpRequest' },
    })
      .done(function (res) {
        const $newCard = $(res.card_html);
        activeEditCard.replaceWith($newCard);
        activeEditCard = $newCard;
        if (editModal) editModal.hide();

        // If saved as inactive, immediately prompt "Post is inactive, delete it?"
        if (!res.is_active && inactiveModal) {
          activeDeleteCard = $newCard;
          activeDeleteUrl = $newCard.data('deleteUrl');
          inactiveModal.show();
        }
      })
      .fail(function (xhr) {
        const errs = (xhr.responseJSON && xhr.responseJSON.errors) || ['Could not save changes.'];
        $('#kl-edit-error').text(errs[0]).prop('hidden', false);
      });
  });

  // Open Delete Modal
  $(document).on('click', '.kl-open-delete-btn', function () {
    const $card = $(this).closest('article.kl-post');
    activeDeleteCard = $card;
    activeDeleteUrl = $card.data('deleteUrl');
    if (deleteModal) deleteModal.show();
  });

  function performDelete(modalToClose) {
    if (!activeDeleteUrl || !activeDeleteCard) return;
    const csrf = $('#kl-feed-csrf').val();
    $.ajax({
      url: activeDeleteUrl,
      method: 'POST',
      data: { csrfmiddlewaretoken: csrf },
      headers: { 'X-CSRFToken': csrf, 'X-Requested-With': 'XMLHttpRequest' },
    }).done(function (res) {
      if (modalToClose) modalToClose.hide();
      activeDeleteCard.fadeOut(180, function () { $(this).remove(); });
      if (typeof res.total !== 'undefined') updateBoostBadges(res.total);
      activeDeleteCard = null;
      activeDeleteUrl = null;
    });
  }

  $('#kl-confirm-delete-post').on('click', function () { performDelete(deleteModal); });
  $('#kl-inactive-confirm-delete').on('click', function () { performDelete(inactiveModal); });

  // Clicking own post's boost pill dismisses its +N unseen badge immediately
  $(document).on('click', '.kl-boost-own-btn', function () {
    const $btn = $(this);
    const $newBadge = $btn.find('.kl-boost-new');
    if (!$newBadge.length) return;
    const csrf = $('#kl-feed-csrf').val();
    $.ajax({
      url: $btn.data('seenUrl'),
      method: 'POST',
      data: { csrfmiddlewaretoken: csrf },
      headers: { 'X-CSRFToken': csrf },
    }).done(function (res) {
      $newBadge.remove();
      if (typeof res.total !== 'undefined') updateBoostBadges(res.total);
    });
  });
})(window.jQuery);