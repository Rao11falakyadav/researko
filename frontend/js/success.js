/* ==========================================================================
   Researko — Registration Success Confirmation Controller
   ========================================================================== */

(function () {
  'use strict';

  const card = document.getElementById('success-card');
  if (!card) return;

  const params = new URLSearchParams(window.location.search);
  const regId = (params.get('id') || '').trim();
  const token = (params.get('token') || '').trim();

  const elId = document.getElementById('conf-id');
  const elEmail = document.getElementById('conf-email');
  const elDate = document.getElementById('conf-date');
  const elPosition = document.getElementById('conf-position');
  const elStatus = document.getElementById('conf-status');
  const elMessage = document.getElementById('conf-message');
  const elReferralInput = document.getElementById('referral-link-input');
  const elReferralCount = document.getElementById('referral-count-label');
  const copyRefBtn = document.getElementById('btn-copy-referral');
  const shareBtn = document.getElementById('btn-share-researko');
  const errorBox = document.getElementById('success-error');
  const detailsWrap = document.getElementById('success-details');

  function formatDate(isoStr) {
    if (!isoStr) return 'Just now';
    try {
      return new Date(isoStr).toLocaleDateString(undefined, {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      });
    } catch (_) {
      return isoStr;
    }
  }

  function renderConfirmation(data) {
    if (!data || !data.registration_id) return;

    const origin = window.location.origin;
    const referralUrl = `${origin}/waitlist.html?ref=${encodeURIComponent(data.referral_code)}`;

    elId.textContent = data.registration_id;
    elEmail.textContent = data.email;
    elDate.textContent = formatDate(data.created_at);
    elPosition.textContent = `#${data.waitlist_position}`;
    elStatus.textContent = (data.status || 'new').toUpperCase();
    elMessage.textContent = `Thank you, ${data.full_name}! A confirmation summary has been generated for ${data.email}. Keep your unique registration ID (${data.registration_id}) for early-access cohort updates.`;
    elReferralInput.value = referralUrl;
    elReferralCount.textContent = `${data.referral_count || 0} researcher(s) joined through your link`;

    detailsWrap.classList.remove('hidden');
    errorBox.classList.add('hidden');

    if (token && window.history && window.history.replaceState) {
      const cleanUrl = `${window.location.pathname}?${new URLSearchParams({ id: data.registration_id }).toString()}`;
      window.history.replaceState({}, '', cleanUrl);
    }
  }

  async function loadStatus() {
    if (regId && token) {
      try {
        const res = await fetch(
          `/api/waitlist/status/?id=${encodeURIComponent(regId)}&token=${encodeURIComponent(token)}`
        );
        if (res.ok) {
          const data = await res.json();
          renderConfirmation(data);
          return;
        }
      } catch (_) {}
    }

    // Fallback to immediate post-submit confirmation stored in the same browser session
    try {
      const cached = sessionStorage.getItem('researko_last_confirmation');
      if (cached) {
        const parsed = JSON.parse(cached);
        const idMatches = !regId || parsed.registration_id === regId;
        const tokenMatches = !token || parsed.access_token === token;
        if (idMatches && tokenMatches) {
          renderConfirmation(parsed);
          return;
        }
      }
    } catch (_) {}

    detailsWrap.classList.add('hidden');
    errorBox.classList.remove('hidden');
  }

  if (copyRefBtn) {
    copyRefBtn.addEventListener('click', async () => {
      const url = elReferralInput.value;
      if (!url) return;
      try {
        await navigator.clipboard.writeText(url);
        const oldText = copyRefBtn.textContent;
        copyRefBtn.textContent = 'Copied!';
        setTimeout(() => {
          copyRefBtn.textContent = oldText;
        }, 2000);
      } catch (_) {
        elReferralInput.select();
        document.execCommand('copy');
      }
    });
  }

  if (shareBtn) {
    shareBtn.addEventListener('click', async () => {
      const shareUrl = elReferralInput.value || `${window.location.origin}/`;
      const shareText =
        'I just joined the Researko early-access waitlist — a global research discovery and collaboration ecosystem. Join me!';

      if (navigator.share) {
        try {
          await navigator.share({
            title: 'Researko — Research. Connect. Collaborate.',
            text: shareText,
            url: shareUrl,
          });
          return;
        } catch (_) {}
      }

      const tweetUrl = `https://twitter.com/intent/tweet?text=${encodeURIComponent(shareText)}&url=${encodeURIComponent(shareUrl)}`;
      window.open(tweetUrl, '_blank', 'noopener,noreferrer');
    });
  }

  loadStatus();
})();
