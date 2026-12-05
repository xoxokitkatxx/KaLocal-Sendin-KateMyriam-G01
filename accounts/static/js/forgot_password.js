(function ($) {
  'use strict';
  if (!$ || !window.bootstrap) return;

  const modalEl = document.getElementById('forgotPasswordModal');
  if (!modalEl) return;

  const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
  const $form = $('#kl-fp-form');
  const $email = $('#kl-fp-email');
  const $pw = $('#kl-fp-new');
  const $confirm = $('#kl-fp-confirm');
  const $strength = $('#kl-fp-strength');
  const $strengthText = $('#kl-fp-strength-text');
  let focusUsernameAfterClose = false;

  const LABELS = {
    0: 'At least 8 characters, mixing letters and numbers.',
    1: 'Weak',
    2: 'Fair',
    3: 'Good',
    4: 'Strong',
  };

  function scorePassword(val) {
    if (!val) return 0;
    let score = 0;
    if (val.length >= 8) score += 1;
    if (/[a-z]/.test(val) && /[A-Z]/.test(val)) score += 1;
    if (/\d/.test(val)) score += 1;
    if (/[^A-Za-z0-9]/.test(val) || val.length >= 12) score += 1;
    return Math.max(1, Math.min(4, score));
  }

  function clearErrors() {
    $('#kl-fp-err-email, #kl-fp-err-new_password, #kl-fp-err-confirm_password').text('');
    $email.add($pw).add($confirm).removeClass('is-invalid');
  }

  function showErrors(errors) {
    clearErrors();
    if (errors.email) { $('#kl-fp-err-email').text(errors.email); $email.addClass('is-invalid'); }
    if (errors.new_password) { $('#kl-fp-err-new_password').text(errors.new_password); $pw.addClass('is-invalid'); }
    if (errors.confirm_password) { $('#kl-fp-err-confirm_password').text(errors.confirm_password); $confirm.addClass('is-invalid'); }
  }

  function resetModalState() {
    $form[0].reset();
    clearErrors();
    $pw.add($confirm).attr('type', 'password');
    $strength.attr('data-score', '0');
    $strengthText.text(LABELS[0]);
    $('#kl-fp-form-view').prop('hidden', false);
    $('#kl-fp-success-view').prop('hidden', true);
    $('#kl-fp-submit').prop('disabled', false).text('Reset Password');
  }

  $('#kl-open-forgot-btn').on('click', function () {
    focusUsernameAfterClose = false;
    resetModalState();
    modal.show();
  });

  modalEl.addEventListener('shown.bs.modal', function () {
    $email.trigger('focus');
  });

  modalEl.addEventListener('hidden.bs.modal', function () {
    resetModalState();
    if (focusUsernameAfterClose) {
      $('#id_username').trigger('focus');
    } else {
      $('#kl-open-forgot-btn').trigger('focus');
    }
  });

  // Live 4-segment strength meter
  $pw.on('input', function () {
    const sc = scorePassword($(this).val());
    $strength.attr('data-score', String(sc));
    $strengthText.text(LABELS[sc]);
  });

  // Show/hide passwords toggle
  $('#kl-fp-show').on('change', function () {
    const type = $(this).is(':checked') ? 'text' : 'password';
    $pw.add($confirm).attr('type', type);
  });

  // Client validation + AJAX POST submit
  $form.on('submit', function (e) {
    e.preventDefault();
    const emailVal = $.trim($email.val());
    const pwVal = $pw.val();
    const confirmVal = $confirm.val();
    const errs = {};

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailVal)) {
      errs.email = 'Enter a valid email address.';
    }
    if (pwVal.length < 8 || !/[A-Za-z]/.test(pwVal) || !/\d/.test(pwVal)) {
      errs.new_password = 'Use at least 8 characters with letters and numbers.';
    }
    if (pwVal !== confirmVal) {
      errs.confirm_password = 'Passwords do not match.';
    }
    if (Object.keys(errs).length) {
      showErrors(errs);
      return;
    }

    clearErrors();
    const csrf = $form.find('input[name="csrfmiddlewaretoken"]').val();
    $('#kl-fp-submit').prop('disabled', true).text('Updating...');

    $.ajax({
      url: $form.attr('action'),
      method: 'POST',
      data: {
        csrfmiddlewaretoken: csrf,
        email: emailVal,
        new_password: pwVal,
        confirm_password: confirmVal,
      },
      headers: { 'X-CSRFToken': csrf },
    })
      .done(function (res) {
        if (res && res.ok) {
          $('#kl-fp-form-view').prop('hidden', true);
          $('#kl-fp-success-view').prop('hidden', false);
        }
      })
      .fail(function (xhr) {
        $('#kl-fp-submit').prop('disabled', false).text('Reset Password');
        const serverErrs = (xhr.responseJSON && xhr.responseJSON.errors) || {
          email: 'Something went wrong. Please try again.',
        };
        showErrors(serverErrs);
      });
  });

  $('#kl-fp-back-login').on('click', function () {
    focusUsernameAfterClose = true;
    modal.hide();
  });
})(window.jQuery);