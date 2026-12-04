(function ($) {
  'use strict';

  if (!$ || !window.bootstrap) {
    return;
  }

  const modalEl = document.getElementById('vendorModal');
  const $modalBody = $('#vendorModalBody');
  if (!modalEl || !$modalBody.length) {
    return;
  }

  const cache = {};
  let activeUrl = null;

  function renderLoading() {
    $modalBody.html(
      '<div style="text-align:center;padding:48px 16px">' +
        '<span id="vendorModalTitle" class="visually-hidden">Loading vendor summary</span>' +
        '<div class="spinner-border text-primary" role="status">' +
          '<span class="visually-hidden">Loading...</span>' +
        '</div>' +
        '<p style="margin:12px 0 0;font-weight:700;opacity:.75">Loading vendor summary...</p>' +
      '</div>'
    );
  }

  function renderError(url) {
    const $wrap = $('<div style="text-align:center;padding:40px 16px"></div>');
    $wrap.append('<span id="vendorModalTitle" class="visually-hidden">Error loading vendor</span>');
    $wrap.append('<p style="margin:0 0 16px;font-weight:800;color:#B01C26">Couldn\u2019t load this vendor. Please try again.</p>');
    const $retry = $('<button type="button" class="kl-btn kl-btn--blue kl-btn--sm">Retry</button>');
    $retry.on('click', function () {
      loadSummary(url);
    });
    $wrap.append($retry);
    $modalBody.empty().append($wrap);
  }

  function loadSummary(url) {
    activeUrl = url;

    if (Object.prototype.hasOwnProperty.call(cache, url)) {
      $modalBody.html(cache[url]);
      return;
    }

    renderLoading();

    $.get(url)
      .done(function (html) {
        cache[url] = html;
        if (activeUrl === url) {
          $modalBody.html(html);
        }
      })
      .fail(function () {
        if (activeUrl === url) {
          renderError(url);
        }
      });
  }

  $(document).on('click', '.kl-vcard', function () {
    const url = $(this).data('summaryUrl');
    if (!url) {
      return;
    }
    const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();
    loadSummary(url);
  });
})(window.jQuery);