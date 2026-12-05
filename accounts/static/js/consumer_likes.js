(function ($) {
  'use strict';
  if (!$) return;

  const $grid = $('.kl-products');
  const isLikedFilter = String($grid.data('likedOnly')) === '1';
  const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function getCsrf() {
    return $('#kl-lm-csrf').val() || $('input[name="csrfmiddlewaretoken"]').first().val() || '';
  }

  $(document).on('click', '.kl-fav-btn', function () {
    const $btn = $(this);
    const url = $btn.data('likeUrl');
    if (!url) return;

    const csrf = getCsrf();
    $.ajax({
      url: url,
      method: 'POST',
      data: { csrfmiddlewaretoken: csrf },
      headers: { 'X-CSRFToken': csrf },
    }).done(function (res) {
      $btn.toggleClass('is-liked', Boolean(res.liked));
      $btn.attr('aria-pressed', res.liked ? 'true' : 'false');
      $('#kl-liked-count').text(res.count);

      // If currently viewing Liked Products and user unlikes a card, remove it smoothly
      if (isLikedFilter && !res.liked) {
        const $card = $btn.closest('.kl-product');
        const removeCard = function () {
          $card.remove();
          if (!$('.kl-product').length) {
            window.location.reload();
          }
        };
        if (reducedMotion) removeCard();
        else $card.fadeOut(180, removeCard);
      }
    });
  });
})(window.jQuery);