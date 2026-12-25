/* ==========================================================================
   Researko — Admin Dashboard Controller
   ========================================================================== */

(function () {
  'use strict';

  const loginGate = document.getElementById('login-gate');
  const dashboardShell = document.getElementById('dashboard-shell');
  const loginForm = document.getElementById('admin-login-form');
  const loginError = document.getElementById('login-error');
  const logoutBtn = document.getElementById('btn-admin-logout');
  const adminUsernameEl = document.getElementById('admin-username-badge');

  // Navigation tabs
  const navButtons = Array.from(document.querySelectorAll('.sidebar-link[data-tab]'));
  const tabSections = Array.from(document.querySelectorAll('.dashboard-tab'));

  // Filters
  const searchInput = document.getElementById('filter-search');
  const countrySelect = document.getElementById('filter-country');
  const institutionSelect = document.getElementById('filter-institution');
  const domainSelect = document.getElementById('filter-domain');
  const roleSelect = document.getElementById('filter-role');
  const statusSelect = document.getElementById('filter-status');
  const exportBtn = document.getElementById('btn-export-csv');
  const refreshBtn = document.getElementById('btn-refresh-data');

  // Table & pagination
  const tableBody = document.getElementById('registrations-tbody');
  const paginationSummary = document.getElementById('pagination-summary');
  const prevPageBtn = document.getElementById('btn-page-prev');
  const nextPageBtn = document.getElementById('btn-page-next');

  // Detail modal
  const detailBackdrop = document.getElementById('detail-modal-backdrop');
  const closeDrawerBtn = document.getElementById('btn-close-drawer');
  const drawerBody = document.getElementById('drawer-body');
  const drawerTitle = document.getElementById('drawer-reg-id');
  const drawerSaveBtn = document.getElementById('btn-save-status');
  const drawerStatusSelect = document.getElementById('drawer-status-select');
  const drawerNotesInput = document.getElementById('drawer-admin-notes');
  const drawerSaveMsg = document.getElementById('drawer-save-msg');

  let currentPage = 1;
  let totalPages = 1;
  let activeDetailId = null;
  let searchDebounce = null;

  function getCookie(name) {
    const match = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'));
    return match ? decodeURIComponent(match[2]) : '';
  }

  async function ensureCsrfToken() {
    let token = getCookie('csrftoken');
    if (token) return token;
    try {
      await fetch('/api/admin/session/', { credentials: 'same-origin' });
      token = getCookie('csrftoken');
    } catch (_) {}
    return token;
  }

  const dashboardError = document.getElementById('dashboard-error');
  let lastFocusedElement = null;

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeUrl(value) {
    try {
      const url = new URL(String(value || '').trim());
      return url.protocol === 'http:' || url.protocol === 'https:' ? escapeHtml(url.href) : '';
    } catch (_) {
      return '';
    }
  }

  function showDashboardError(message) {
    if (!dashboardError) return;
    dashboardError.textContent = message;
    dashboardError.classList.remove('hidden');
  }

  function clearDashboardError() {
    if (!dashboardError) return;
    dashboardError.textContent = '';
    dashboardError.classList.add('hidden');
  }

  function switchTab(tabName) {
    navButtons.forEach((btn) => btn.classList.toggle('active', btn.dataset.tab === tabName));
    tabSections.forEach((sec) => sec.classList.toggle('hidden', sec.id !== `tab-${tabName}`));
  }

  navButtons.forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  function buildFilterParams(includePage = true) {
    const params = new URLSearchParams();
    if (searchInput.value.trim()) params.set('search', searchInput.value.trim());
    if (countrySelect.value) params.set('country', countrySelect.value);
    if (institutionSelect.value) params.set('institution', institutionSelect.value);
    if (domainSelect.value) params.set('domain', domainSelect.value);
    if (roleSelect.value) params.set('role', roleSelect.value);
    if (statusSelect.value) params.set('status', statusSelect.value);
    if (includePage) {
      params.set('page', String(currentPage));
      params.set('page_size', '20');
    }
    return params;
  }

  function renderBarList(containerId, items, labelKey, countKey = 'count') {
    const el = document.getElementById(containerId);
    if (!el) return;
    if (!items || items.length === 0) {
      el.innerHTML = '<p style="color: var(--text-muted); font-size: 0.85rem;">No registration data yet.</p>';
      return;
    }
    const maxVal = Math.max(1, ...items.map((i) => i[countKey] || 0));
    el.innerHTML = items
      .filter((i) => (i[countKey] || 0) > 0)
      .slice(0, 8)
      .map((item) => {
        const pct = Math.round(((item[countKey] || 0) / maxVal) * 100);
        return `
          <div class="bar-row">
            <div class="bar-row-head">
              <span>${escapeHtml(item[labelKey] || 'Unspecified')}</span>
              <span>${item[countKey]}</span>
            </div>
            <div class="bar-track">
              <div class="bar-fill" style="width: ${pct}%;"></div>
            </div>
          </div>
        `;
      })
      .join('');

    if (!el.innerHTML.trim()) {
      el.innerHTML = '<p style="color: var(--text-muted); font-size: 0.85rem;">No counts recorded yet.</p>';
    }
  }

  function renderDailyTrend(trend) {
    const el = document.getElementById('trend-chart');
    if (!el || !trend) return;
    const maxCount = Math.max(1, ...trend.map((d) => d.count));
    el.innerHTML = trend
      .map((d) => {
        const heightPct = Math.max(4, Math.round((d.count / maxCount) * 100));
        const label = d.date.slice(5);
        return `
          <div class="trend-col" title="${escapeHtml(d.date)}: ${escapeHtml(d.count)} registrations">
            <div class="trend-bar" style="height: ${heightPct}%;"></div>
            <span class="trend-date">${escapeHtml(label)}</span>
          </div>
        `;
      })
      .join('');
  }

  function populateSelect(selectEl, options, defaultLabel) {
    if (!selectEl) return;
    const current = selectEl.value;
    selectEl.innerHTML = `<option value="">${escapeHtml(defaultLabel)}</option>`;
    options.forEach((opt) => {
      const val = typeof opt === 'string' ? opt : opt.slug;
      const label = typeof opt === 'string' ? opt : opt.name;
      const optionEl = document.createElement('option');
      optionEl.value = val;
      optionEl.textContent = label;
      selectEl.appendChild(optionEl);
    });
    selectEl.value = current;
  }

  async function loadAnalytics() {
    try {
      const res = await fetch('/api/admin/analytics/', { credentials: 'same-origin' });
      if (res.status === 401 || res.status === 403) {
        showLoginGate();
        return;
      }
      if (!res.ok) {
        showDashboardError('Could not load analytics. Please try refreshing.');
        return;
      }
      const data = await res.json();

      document.getElementById('kpi-total').textContent = data.summary.total_registrations;
      document.getElementById('kpi-today').textContent = data.summary.registrations_today;
      document.getElementById('kpi-week').textContent = data.summary.registrations_this_week;
      document.getElementById('kpi-invited').textContent = data.summary.status_breakdown.invited || 0;
      document.getElementById('kpi-status-sub').textContent =
        `New: ${data.summary.status_breakdown.new || 0} · Reviewed: ${data.summary.status_breakdown.reviewed || 0}`;

      renderBarList('dist-countries', data.country_distribution, 'country');
      renderBarList('dist-universities', data.university_distribution, 'university_institution');
      renderBarList('dist-domains', data.domain_distribution, 'name');
      renderBarList('dist-roles', data.role_distribution, 'current_role');
      renderBarList('dist-participation', data.participation_distribution, 'name');
      renderBarList('dist-discovery', data.discovery_distribution, 'discovery_source');
      renderDailyTrend(data.daily_trend);

      populateSelect(countrySelect, data.filter_options.countries, 'All Countries');
      populateSelect(institutionSelect, data.filter_options.institutions, 'All Institutions');
      populateSelect(domainSelect, data.filter_options.domains, 'All Domains');
      populateSelect(roleSelect, data.filter_options.roles, 'All Roles');
      clearDashboardError();
    } catch (_) {
      showDashboardError('Network error while loading analytics.');
    }
  }

  async function loadRegistrations() {
    try {
      const params = buildFilterParams(true);
      const res = await fetch(`/api/admin/registrations/?${params.toString()}`, {
        credentials: 'same-origin',
      });
      if (res.status === 401 || res.status === 403) {
        showLoginGate();
        return;
      }
      if (!res.ok) {
        showDashboardError('Could not load registrations. Please try refreshing.');
        return;
      }
      const data = await res.json();
      currentPage = data.page;
      totalPages = data.total_pages;

      if (!data.results.length) {
        tableBody.innerHTML =
          '<tr><td colspan="8" style="text-align: center; padding: 32px; color: var(--text-muted);">No matching registrations found.</td></tr>';
      } else {
        tableBody.innerHTML = data.results
          .map((r) => {
            const domains = (r.research_domains || []).slice(0, 2).join(', ');
            const extraCount = (r.research_domains || []).length - 2;
            const domainDisplay = extraCount > 0 ? `${domains} +${extraCount}` : domains;
            const dateLabel = new Date(r.created_at).toLocaleDateString();
            return `
              <tr data-reg-id="${escapeHtml(r.registration_id)}" tabindex="0" role="button" aria-label="Inspect registration ${escapeHtml(r.registration_id)} for ${escapeHtml(r.full_name)}">
                <td style="font-family: var(--font-mono); color: var(--accent-sky); font-weight: 600;">${escapeHtml(r.registration_id)}</td>
                <td style="color: var(--text-primary); font-weight: 600;">${escapeHtml(r.full_name)}</td>
                <td>${escapeHtml(r.email)}</td>
                <td>${escapeHtml(r.current_role)}</td>
                <td>${escapeHtml(r.university_institution)}</td>
                <td>${escapeHtml(domainDisplay)}</td>
                <td style="white-space: nowrap;">${escapeHtml(dateLabel)}</td>
                <td><span class="status-pill ${escapeHtml(r.status)}">${escapeHtml(r.status)}</span></td>
              </tr>
            `;
          })
          .join('');
      }

      paginationSummary.textContent = `Showing page ${data.page} of ${data.total_pages} (${data.count} total)`;
      prevPageBtn.disabled = data.page <= 1;
      nextPageBtn.disabled = data.page >= data.total_pages;
      clearDashboardError();
    } catch (_) {
      showDashboardError('Network error while loading registrations.');
    }
  }

  async function openDetailDrawer(regId) {
    try {
      const res = await fetch(`/api/admin/registrations/${encodeURIComponent(regId)}/`, {
        credentials: 'same-origin',
      });
      if (res.status === 401 || res.status === 403) {
        showLoginGate();
        return;
      }
      if (!res.ok) {
        showDashboardError('Could not load registration details.');
        return;
      }
      const r = await res.json();
      activeDetailId = r.registration_id;
      if (detailBackdrop.classList.contains('hidden')) {
        lastFocusedElement = document.activeElement;
      }
    drawerTitle.textContent = `${r.registration_id} · ${r.full_name}`;
    drawerStatusSelect.value = r.status;
    drawerNotesInput.value = r.admin_notes || '';
    drawerSaveMsg.textContent = '';

    const linkButton = (label, rawUrl) => {
      const url = safeUrl(rawUrl);
      return url
        ? `<a href="${url}" target="_blank" rel="noopener noreferrer" style="color:var(--accent-sky)">${label}</a>`
        : '';
    };

    const links = [
      linkButton('LinkedIn', r.linkedin_url),
      linkButton('Google Scholar', r.google_scholar_url),
      r.orcid_id ? `ORCID: ${escapeHtml(r.orcid_id)}` : '',
      linkButton('GitHub', r.github_url),
      linkButton('Website', r.personal_website),
    ].filter(Boolean);

    const activitiesHtml = (r.activities || [])
      .map(
        (a) =>
          `<div style="font-size:0.82rem; padding:6px 0; border-bottom:1px solid rgba(148,163,184,0.08);">
            <strong style="color:var(--text-primary);">${escapeHtml(a.action)}</strong>
            <span style="color:var(--text-muted);">(${escapeHtml(a.actor)})</span> —
            <span style="color:var(--text-secondary);">${escapeHtml(a.details)}</span>
          </div>`
      )
      .join('');

    drawerBody.innerHTML = `
      <div class="drawer-section">
        <h4>Personal &amp; Academic Profile</h4>
        <div class="kv-grid">
          <div class="kv-item"><label>Email</label><span>${escapeHtml(r.email)}</span></div>
          <div class="kv-item"><label>Waitlist Position</label><span>#${r.waitlist_position}</span></div>
          <div class="kv-item"><label>Location</label><span>${escapeHtml(r.city)}, ${escapeHtml(r.country)}</span></div>
          <div class="kv-item"><label>Current Role</label><span>${escapeHtml(r.current_role)}</span></div>
          <div class="kv-item"><label>Institution</label><span>${escapeHtml(r.university_institution)}</span></div>
          <div class="kv-item"><label>Education &amp; Degree</label><span>${escapeHtml(r.education_level)} · ${escapeHtml(r.degree)}</span></div>
          <div class="kv-item"><label>Department</label><span>${escapeHtml(r.department)}</span></div>
          <div class="kv-item"><label>Graduation Year</label><span>${escapeHtml(r.graduation_year || '—')}</span></div>
        </div>
      </div>

      <div class="drawer-section">
        <h4>Research Interests &amp; Participation</h4>
        <div class="kv-item" style="margin-bottom:10px;">
          <label>Domains</label>
          <span>${escapeHtml((r.research_domains || []).join(', '))}${r.other_research_domain ? ` (${escapeHtml(r.other_research_domain)})` : ''}</span>
        </div>
        <div class="kv-item" style="margin-bottom:10px;">
          <label>Specific Topics &amp; Keywords</label>
          <span>${escapeHtml(r.specific_topics || '—')} ${r.keywords ? `· [${escapeHtml(r.keywords)}]` : ''}</span>
        </div>
        <div class="kv-item" style="margin-bottom:10px;">
          <label>Current Project</label>
          <span>${escapeHtml(r.current_project || '—')}</span>
        </div>
        <div class="kv-item" style="margin-bottom:10px;">
          <label>Participation Goals</label>
          <span>${escapeHtml((r.participation_preferences || []).join(', '))}</span>
        </div>
        <div class="kv-item">
          <label>Biggest Challenge</label>
          <span>${escapeHtml(r.biggest_challenge)}</span>
        </div>
      </div>

      <div class="drawer-section">
        <h4>Links &amp; Attribution</h4>
        <div class="kv-grid">
          <div class="kv-item"><label>Discovery Source</label><span>${escapeHtml(r.discovery_source)}</span></div>
          <div class="kv-item"><label>Most Excited Feature</label><span>${escapeHtml(r.most_excited_feature)}</span></div>
          <div class="kv-item"><label>Referral Code / Count</label><span>${escapeHtml(r.referral_code)} (${r.referral_count || 0} referrals)</span></div>
          <div class="kv-item"><label>Professional Links</label><span>${links.length ? links.join(' · ') : 'None provided'}</span></div>
        </div>
      </div>

      <div class="drawer-section" style="border-bottom:none;">
        <h4>Activity Log</h4>
        ${activitiesHtml || '<p style="color:var(--text-muted); font-size:0.84rem;">No activity logged yet.</p>'}
      </div>
    `;

      detailBackdrop.classList.remove('hidden');
      if (closeDrawerBtn) closeDrawerBtn.focus();
      clearDashboardError();
    } catch (_) {
      showDashboardError('Network error while loading registration details.');
    }
  }

  function closeDrawer() {
    detailBackdrop.classList.add('hidden');
    activeDetailId = null;
    if (lastFocusedElement && typeof lastFocusedElement.focus === 'function') {
      lastFocusedElement.focus();
    }
  }

  function showLoginGate() {
    dashboardShell.classList.add('hidden');
    loginGate.classList.remove('hidden');
  }

  async function showDashboard(username) {
    loginGate.classList.add('hidden');
    dashboardShell.classList.remove('hidden');
    if (adminUsernameEl && username) {
      adminUsernameEl.textContent = `Signed in as ${username}`;
    }
    await Promise.all([loadAnalytics(), loadRegistrations()]);
  }

  async function checkSession() {
    try {
      const res = await fetch('/api/admin/session/', { credentials: 'same-origin' });
      const data = await res.json();
      if (data.authenticated) {
        await showDashboard(data.username);
      } else {
        showLoginGate();
      }
    } catch (_) {
      showLoginGate();
    }
  }

  if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      loginError.classList.add('hidden');
      const username = document.getElementById('login-username').value.trim();
      const password = document.getElementById('login-password').value;

      try {
        const csrfToken = await ensureCsrfToken();
        const res = await fetch('/api/admin/login/', {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken,
          },
          body: JSON.stringify({ username, password }),
        });

        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          loginError.textContent = data.detail || 'Authentication failed.';
          loginError.classList.remove('hidden');
          return;
        }
        await showDashboard(data.username);
      } catch (_) {
        loginError.textContent = 'Network error while signing in. Please try again.';
        loginError.classList.remove('hidden');
      }
    });
  }

  if (logoutBtn) {
    logoutBtn.addEventListener('click', async () => {
      try {
        const csrfToken = await ensureCsrfToken();
        await fetch('/api/admin/logout/', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'X-CSRFToken': csrfToken },
        });
      } finally {
        showLoginGate();
      }
    });
  }

  tableBody.addEventListener('click', (e) => {
    const row = e.target.closest('tr[data-reg-id]');
    if (row) {
      openDetailDrawer(row.dataset.regId);
    }
  });

  tableBody.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const row = e.target.closest('tr[data-reg-id]');
    if (row) {
      e.preventDefault();
      openDetailDrawer(row.dataset.regId);
    }
  });

  if (closeDrawerBtn) {
    closeDrawerBtn.addEventListener('click', closeDrawer);
  }

  detailBackdrop.addEventListener('click', (e) => {
    if (e.target === detailBackdrop) {
      closeDrawer();
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !detailBackdrop.classList.contains('hidden')) {
      closeDrawer();
    }
  });

  if (drawerSaveBtn) {
    drawerSaveBtn.addEventListener('click', async () => {
      if (!activeDetailId) return;
      drawerSaveBtn.disabled = true;
      drawerSaveMsg.textContent = 'Saving...';
      try {
        const csrfToken = await ensureCsrfToken();
        const res = await fetch(`/api/admin/registrations/${encodeURIComponent(activeDetailId)}/`, {
          method: 'PATCH',
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken,
          },
          body: JSON.stringify({
            status: drawerStatusSelect.value,
            admin_notes: drawerNotesInput.value,
          }),
        });
        if (res.ok) {
          drawerSaveMsg.textContent = 'Saved successfully.';
          await Promise.all([loadAnalytics(), loadRegistrations()]);
          await openDetailDrawer(activeDetailId);
        } else {
          drawerSaveMsg.textContent = 'Failed to update status.';
        }
      } catch (_) {
        drawerSaveMsg.textContent = 'Network error while saving changes.';
      } finally {
        drawerSaveBtn.disabled = false;
      }
    });
  }

  // Filters & Pagination
  [countrySelect, institutionSelect, domainSelect, roleSelect, statusSelect].forEach((el) => {
    el.addEventListener('change', () => {
      currentPage = 1;
      loadRegistrations();
    });
  });

  searchInput.addEventListener('input', () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(() => {
      currentPage = 1;
      loadRegistrations();
    }, 250);
  });

  prevPageBtn.addEventListener('click', () => {
    if (currentPage > 1) {
      currentPage -= 1;
      loadRegistrations();
    }
  });

  nextPageBtn.addEventListener('click', () => {
    if (currentPage < totalPages) {
      currentPage += 1;
      loadRegistrations();
    }
  });

  exportBtn.addEventListener('click', () => {
    const params = buildFilterParams(false);
    window.location.href = `/api/admin/export/?${params.toString()}`;
  });

  refreshBtn.addEventListener('click', () => {
    Promise.all([loadAnalytics(), loadRegistrations()]);
  });

  checkSession();
})();
