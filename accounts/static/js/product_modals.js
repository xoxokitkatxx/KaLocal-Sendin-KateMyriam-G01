(function ($) {
  'use strict';
  if (!$ || !window.bootstrap) return;

  const pdEl = document.getElementById('productDetailModal');
  const pfEl = document.getElementById('productFormModal');
  const pdModal = pdEl ? window.bootstrap.Modal.getOrCreateInstance(pdEl) : null;
  const pfModal = pfEl ? window.bootstrap.Modal.getOrCreateInstance(pfEl) : null;

  let currentProduct = null;
  let photoIdx = 0;

  function renderCarousel() {
    const photos = (currentProduct && currentProduct.photos) || [];
    const total = photos.length;
    $('#kl-pd-counter').text(total ? (photoIdx + 1) + ' / ' + total : '0 / 0');
    if (total) {
      $('#kl-pd-main-img').attr('src', photos[photoIdx].url).attr('alt', currentProduct.name).prop('hidden', false);
      $('#kl-pd-placeholder').prop('hidden', true);
    } else {
      $('#kl-pd-main-img').prop('hidden', true);
      $('#kl-pd-placeholder').prop('hidden', false);
    }
    $('#kl-pd-prev, #kl-pd-next').prop('hidden', total <= 1);
    const $thumbs = $('#kl-pd-thumbs').empty();
    photos.forEach(function (p, i) {
      $('<button type="button" class="kl-pd-thumb' + (i === photoIdx ? ' is-active' : '') + '"><img src="' + p.url + '" alt=""></button>')
        .on('click', function () { photoIdx = i; renderCarousel(); })
        .appendTo($thumbs);
    });
  }

  $('#kl-pd-prev').on('click', function () {
    const n = currentProduct.photos.length;
    photoIdx = (photoIdx - 1 + n) % n;
    renderCarousel();
  });
  $('#kl-pd-next').on('click', function () {
    const n = currentProduct.photos.length;
    photoIdx = (photoIdx + 1) % n;
    renderCarousel();
  });

  // Open Expanded Product Detail Modal from any product card or "View Product" button
  $(document).on('click', '[data-product-detail-url]', function (e) {
    if ($(e.target).closest('a, button').not('[data-product-detail-url]').length) return;
    if (!pdModal) return;
    const url = $(this).data('productDetailUrl');
    $('#kl-pd-body').prop('hidden', true);
    $('#kl-pd-loading').prop('hidden', false);
    pdModal.show();

    $.getJSON(url).done(function (p) {
      currentProduct = p;
      photoIdx = 0;
      renderCarousel();
      $('#kl-pd-cat').attr('class', p.category_class).text(p.category_label);
      $('#pdTitle').text(p.name);
      $('#kl-pd-price').html('&#8369;' + p.price);
      $('#kl-pd-desc').text(p.description || (p.is_owner ? 'No description yet. Tap Edit card to add one.' : 'No description provided.'));
      $('#kl-pd-meta-cat').text(p.category_label);
      $('#kl-pd-meta-brgy').text(p.vendor.barangay + ', ' + p.vendor.city);
      $('#kl-pd-meta-posted').text(p.posted_ago);
      $('#kl-pd-meta-photos').text(p.photos.length);

      if (p.is_owner) {
        $('#kl-pd-vendor-card, #kl-pd-consumer-actions, #kl-pd-like-btn').prop('hidden', true);
        $('#kl-pd-owner-status').html(p.is_effectively_active ? '<span class="kl-tag">Active</span>' : '<span class="kl-tag kl-tag--inactive">Inactive</span>').prop('hidden', false);
        $('#kl-pd-delete-btn').attr('href', p.delete_url);
        $('#kl-pd-owner-actions').prop('hidden', false);
      } else {
        $('#kl-pd-owner-status, #kl-pd-owner-actions').prop('hidden', true);
        const $av = $('#kl-pd-vendor-avatar');
        if (p.vendor.photo) $av.html('<img src="' + p.vendor.photo + '" alt="">');
        else $av.text(p.vendor.initial);
        $('#kl-pd-vendor-name').text(p.vendor.name);
        $('#kl-pd-vendor-loc').text(p.vendor.barangay + ', ' + p.vendor.city);
        $('#kl-pd-view-loc-btn').attr('data-location-url', p.vendor.location_url).data('locationUrl', p.vendor.location_url);
        $('#kl-pd-msg-btn').attr('href', p.vendor.chat_url);
        $('#kl-pd-like-btn').toggleClass('is-liked', p.user_liked).attr('data-like-url', p.like_url).data('likeUrl', p.like_url).prop('hidden', false);
        $('#kl-pd-vendor-card, #kl-pd-consumer-actions').prop('hidden', false);
      }
      $('#kl-pd-loading').prop('hidden', true);
      $('#kl-pd-body').prop('hidden', false);
    });
  });

  // Add / Edit Product Modal (up to 4 photos)
  let existingPhotos = [];
  let removedPhotoIds = [];
  let newFiles = [];

  function renderFormPhotos() {
    const total = existingPhotos.length + newFiles.length;
    $('#kl-pf-photo-count').text(total + ' / 4');
    $('#kl-pf-add-photos').prop('disabled', total >= 4);
    const $wrap = $('#kl-pf-previews').empty();

    existingPhotos.forEach(function (ph, idx) {
      const $item = $('<div class="kl-preview-item"><img src="' + ph.url + '" alt=""><button type="button" class="kl-preview-remove" aria-label="Remove photo">&times;</button></div>');
      $item.find('button').on('click', function () {
        removedPhotoIds.push(ph.id);
        existingPhotos.splice(idx, 1);
        renderFormPhotos();
      });
      $wrap.append($item);
    });
    newFiles.forEach(function (file, idx) {
      const url = URL.createObjectURL(file);
      const $item = $('<div class="kl-preview-item"><img src="' + url + '" alt=""><button type="button" class="kl-preview-remove" aria-label="Remove photo">&times;</button></div>');
      $item.find('button').on('click', function () {
        newFiles.splice(idx, 1);
        renderFormPhotos();
      });
      $wrap.append($item);
    });
  }

  function openFormModal(mode, productData) {
    if (!pfModal) return;
    $('#kl-pf-error').prop('hidden', true);
    removedPhotoIds = [];
    newFiles = [];
    if (mode === 'edit' && productData) {
      $('#pfTitle').text('Edit card');
      $('#kl-product-modal-form').attr('action', productData.edit_url);
      $('#kl-pf-name').val(productData.name);
      $('#kl-pf-cat').val(productData.category_code);
      $('#kl-pf-price').val(productData.price);
      $('#kl-pf-desc').val(productData.description);
      $('#kl-pf-active').prop('checked', productData.is_active);
      existingPhotos = productData.photos.slice();
    } else {
      $('#pfTitle').text('Add product');
      $('#kl-product-modal-form').attr('action', $('#kl-product-modal-form').data('createUrl') || '/accounts/dashboard/vendor/product/add/');
      $('#kl-product-modal-form')[0].reset();
      $('#kl-pf-active').prop('checked', true);
      existingPhotos = [];
    }
    renderFormPhotos();
    pfModal.show();
  }

  $(document).on('click', '[data-open-product-create]', function (e) {
    e.preventDefault();
    openFormModal('create');
  });
  $(document).on('click', '[data-open-product-edit]', function (e) {
    e.preventDefault();
    $.getJSON($(this).data('openProductEdit')).done(function (p) { openFormModal('edit', p); });
  });
  $('#kl-pd-edit-btn').on('click', function () {
    if (pdModal) pdModal.hide();
    openFormModal('edit', currentProduct);
  });

  $('#kl-pf-add-photos').on('click', function () { $('#kl-pf-file-input').trigger('click'); });
  $('#kl-pf-file-input').on('change', function () {
    const room = 4 - (existingPhotos.length + newFiles.length);
    Array.from(this.files || []).slice(0, Math.max(0, room)).forEach(function (f) { newFiles.push(f); });
    this.value = '';
    renderFormPhotos();
  });

  $('#kl-product-modal-form').on('submit', function (e) {
    e.preventDefault();
    const form = this;
    const fd = new FormData(form);
    if (!$('#kl-pf-active').is(':checked')) fd.delete('is_active');
    removedPhotoIds.forEach(function (id) { fd.append('remove_photos', id); });
    newFiles.forEach(function (f) { fd.append('photos', f); });

    const $btn = $('#kl-pf-submit').prop('disabled', true).text('Saving...');
    $.ajax({
      url: $(form).attr('action'),
      method: 'POST',
      data: fd,
      processData: false,
      contentType: false,
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
    })
      .done(function () { window.location.reload(); })
      .fail(function (xhr) {
        const msg = (xhr.responseJSON && xhr.responseJSON.errors)
          ? Object.values(xhr.responseJSON.errors).flat()[0]
          : 'Please check the product fields and try again.';
        $('#kl-pf-error').text(msg).prop('hidden', false);
        $btn.prop('disabled', false).text('Save changes');
      });
  });
})(window.jQuery);