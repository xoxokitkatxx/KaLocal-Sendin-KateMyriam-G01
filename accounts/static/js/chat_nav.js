(function ($) {
  'use strict';

  if (!$) {
    return;
  }

  function formatUnread(count) {
    return count > 9 ? '9+' : String(count);
  }

  // 1. Poll /chat/unread-count/ every 20 seconds and update badge + notification alert
  const $topbar = $('.kl-topbar');
  const unreadUrl = $topbar.data('unreadUrl');
  const $badge = $('.kl-chat-badge');
  const $alert = $('#kl-unread-alert');
  const $alertNum = $('#kl-unread-alert-num');
  const $alertPlural = $('#kl-unread-alert-plural');

  function updateUnreadUI(count) {
    const safeCount = Math.max(0, parseInt(count, 10) || 0);
    const labelText = formatUnread(safeCount);

    if ($badge.length) {
      $badge.text(labelText);
      $badge.attr('aria-label', safeCount + ' unread messages');
      $badge.prop('hidden', safeCount === 0);
    }

    if ($alert.length) {
      $alertNum.text(labelText);
      $alertPlural.text(safeCount === 1 ? '' : 's');
      $alert.prop('hidden', safeCount === 0);
    }
  }

  if (unreadUrl && $badge.length) {
    window.setInterval(function () {
          $.getJSON(unreadUrl).done(function (data) {
            if (data && typeof data.count !== 'undefined') {
              updateUnreadUI(data.count);
            }
            if (data && typeof data.boost_count !== 'undefined') {
              const $boostBadge = $('.kl-boost-badge');
              const bCount = Math.max(0, parseInt(data.boost_count, 10) || 0);
              $boostBadge.text(formatUnread(bCount));
              $boostBadge.attr('aria-label', bCount + ' new post boosts');
              $boostBadge.prop('hidden', bCount === 0);
            }
          });
    }, 20000);
  }

  // 2. Chatbox: auto-scroll messages to newest on load
  const scrollEl = document.getElementById('kl-chat-scroll');
  if (scrollEl) {
    scrollEl.scrollTop = scrollEl.scrollHeight;
  }

  // 3. Chatbox: mobile conversation list toggle
  $('#kl-chat-list-toggle').on('click', function () {
    $('#kl-chat-list').toggleClass('is-collapsed');
  });

  // 4. Chatbox: live user search dropdown filtering
  const $input = $('#chat-user-search');
  const $resultsBox = $('#kl-user-results');
  const $emptyEl = $('#kl-user-results-empty');
  const $searchWrap = $('.kl-chat-search');

  if ($input.length && $resultsBox.length) {
    const $items = $resultsBox.find('.kl-chat-result-item');

    function filterUsers() {
      const term = $.trim($input.val()).toLowerCase();
      if (!term) {
        $resultsBox.prop('hidden', true);
        return;
      }
      let visibleCount = 0;
      $items.each(function () {
        const $item = $(this);
        const haystack = String($item.data('search') || '');
        const match = haystack.indexOf(term) !== -1;
        $item.toggle(match);
        if (match) {
          visibleCount += 1;
        }
      });
      $emptyEl.prop('hidden', visibleCount > 0);
      $resultsBox.prop('hidden', false);
    }

    $input.on('input', filterUsers);
    $input.on('focus', function () {
      if ($.trim($input.val())) {
        filterUsers();
      }
    });
    $(document).on('click', function (e) {
      if ($searchWrap.length && !$.contains($searchWrap[0], e.target)) {
        $resultsBox.prop('hidden', true);
      }
    });
  }

  // 5. Chatbox: remove attached product card preview
  $('#kl-remove-attach-btn').on('click', function () {
    $('#kl-attach-product-id').val('');
    $('#kl-chat-attach').remove();
    if (window.history && window.history.replaceState) {
      const url = new URL(window.location.href);
      url.searchParams.delete('product');
      window.history.replaceState({}, '', url.pathname + url.search);
    }
  });

  // 6. Mobile Back button: instantly reveal all previous conversations
  $('#kl-chat-back-btn').on('click', function (e) {
    if (window.innerWidth < 900) {
      e.preventDefault();
      $('.kl-chat-shell').removeClass('has-active-thread');
      $('#kl-chat-list').removeClass('is-collapsed');
    }
  });

  // 7. Fast AJAX message sending (no full page reload lag!)
  const $chatForm = $('#kl-chat-form');
  if ($chatForm.length) {
    let sending = false;
    function esc(s) {
      return String(s == null ? '' : s)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    $chatForm.on('submit', function (e) {
      e.preventDefault();
      if (sending) return;

      const $input = $chatForm.find('[name="body"]');
      const body = $.trim($input.val());
      const $err = $('#kl-chat-send-error');
      if (!body) {
        $err.text('Message cannot be empty.').prop('hidden', false);
        return;
      }

      sending = true;
      $err.prop('hidden', true);
      const $btn = $chatForm.find('button[type="submit"]').prop('disabled', true).text('Sending...');

      $.ajax({
        url: $chatForm.attr('action'),
        method: 'POST',
        data: $chatForm.serialize(),
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
      })
        .done(function (res) {
          if (!res || !res.ok) return;
          const roleClass = res.sender_role === 'VENDOR' ? 'kl-bubble--vendor' : 'kl-bubble--consumer';
          let prodHtml = '';
          if (res.product) {
            const imgHtml = res.product.image_url
              ? '<img src="' + esc(res.product.image_url) + '" alt="' + esc(res.product.name) + '">'
              : '<span class="kl-bubble-product-ph">No Img</span>';
            prodHtml =
              '<div class="kl-bubble-product">' + imgHtml +
              '<div class="kl-bubble-product-info">' +
              '<div class="kl-bubble-product-name">' + esc(res.product.name) + '</div>' +
              '<div class="kl-bubble-product-price">&#8369;' + esc(res.product.price) + '</div>' +
              '</div></div>';
          }
          const msgHtml =
            '<div style="display:flex;flex-direction:column;align-items:flex-end">' +
            '<div class="kl-bubble ' + roleClass + ' kl-bubble--me">' + prodHtml +
            '<span class="kl-bubble-text">' + esc(res.body) + '</span></div>' +
            '<span class="kl-muted" style="font-size:11px;margin-top:3px;padding:0 6px;font-weight:700">' +
            esc(res.sent_at) + '</span></div>';

          const $scroller = $('#kl-chat-scroll');
          $scroller.find('p:contains("No messages with")').parent().remove();
          $scroller.append(msgHtml);
          $scroller[0].scrollTop = $scroller[0].scrollHeight;

          $input.val('').trigger('focus');
          $('#kl-attach-product-id').val('');
          $('#kl-chat-attach').remove();
          if (window.history && window.history.replaceState) {
            const u = new URL(window.location.href);
            u.searchParams.delete('product');
            window.history.replaceState({}, '', u.pathname + u.search);
          }
        })
        .fail(function (xhr) {
          const msg = (xhr.responseJSON && xhr.responseJSON.error) || 'Could not send message. Please try again.';
          $err.text(msg).prop('hidden', false);
        })
        .always(function () {
          sending = false;
          $btn.prop('disabled', false).text('Send');
        });
    });
  }
  
})(window.jQuery);