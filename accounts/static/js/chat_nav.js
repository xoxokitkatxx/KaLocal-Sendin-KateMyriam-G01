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
})(window.jQuery);