(function ($) {
  'use strict';
  if (!$) return;

  const $toast = $('#kl-profile-toast');
  let toastTimer = null;

  function showToast(msg) {
    if (!$toast.length) return;
    $toast.text(msg).prop('hidden', false);
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { $toast.prop('hidden', true); }, 3200);
  }

  function getCsrf() {
    return $('#kl-profile-form input[name="csrfmiddlewaretoken"]').val() || '';
  }

  function updateAllAvatars(photoUrl, initialLetter) {
    const html = photoUrl ? '<img src="' + photoUrl + '?t=' + Date.now() + '" alt="Profile photo">' : initialLetter;
    $('#kl-profile-avatar').html(html);
    $('.kl-topbar-user .kl-avatar').html(html);
  }

  // Profile photo preview + AJAX upload/remove
  const $fileInput = $('#kl-photo-input');
  $('#kl-cam-trigger, #kl-photo-btn').on('click', function () { $fileInput.trigger('click'); });

  $fileInput.on('change', function () {
    const file = this.files && this.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = function (e) {
      $('#kl-profile-avatar').html('<img src="' + e.target.result + '" alt="Preview">');
    };
    reader.readAsDataURL(file);

    const fd = new FormData();
    fd.append('csrfmiddlewaretoken', getCsrf());
    fd.append('profile_photo', file);

    $.ajax({
      url: $fileInput.data('uploadUrl'),
      method: 'POST',
      data: fd,
      processData: false,
      contentType: false,
      headers: { 'X-CSRFToken': getCsrf() },
    })
      .done(function (res) {
        updateAllAvatars(res.photo_url, $fileInput.data('initial'));
        $('#kl-photo-btn').text('Change photo');
        $('#kl-photo-remove-btn').prop('hidden', false);
        showToast(res.message || 'Profile photo updated');
      })
      .fail(function (xhr) {
        showToast((xhr.responseJSON && xhr.responseJSON.error) || 'Could not upload photo.');
      });
    this.value = '';
  });

  $('#kl-photo-remove-btn').on('click', function () {
    $.ajax({
      url: $fileInput.data('removeUrl'),
      method: 'POST',
      data: { csrfmiddlewaretoken: getCsrf() },
      headers: { 'X-CSRFToken': getCsrf() },
    }).done(function (res) {
      updateAllAvatars(null, $fileInput.data('initial'));
      $('#kl-photo-btn').text('Add photo');
      $('#kl-photo-remove-btn').prop('hidden', true);
      showToast(res.message || 'Profile photo removed');
    });
  });

  // Active member ON -> OFF confirmation modal
  const $activeToggle = $('#id_is_active_member');
  const modalEl = document.getElementById('inactiveMemberModal');
  let confirmedInactive = false;

  if ($activeToggle.length && modalEl && window.bootstrap) {
    const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);

    $('#kl-profile-form').on('submit', function (e) {
      const wasActive = String($activeToggle.data('initialActive')) === '1';
      if (wasActive && !$activeToggle.is(':checked') && !confirmedInactive) {
        e.preventDefault();
        modal.show();
      }
    });

    $('#kl-inactive-confirm').on('click', function () {
      confirmedInactive = true;
      modal.hide();
      $('#kl-profile-form')[0].submit();
    });

    // Cancel or Esc reverts switch back to ON
    modalEl.addEventListener('hidden.bs.modal', function () {
      if (!confirmedInactive) {
        $activeToggle.prop('checked', true);
      }
    });
  }
})(window.jQuery);