/* ==========================================================================
   Researko — Five-Step Registration Controller
   ========================================================================== */

(function () {
  'use strict';

  const form = document.getElementById('waitlist-form');
  if (!form) return;

  const DRAFT_KEY = 'researko_waitlist_draft_v1';
  const totalSteps = 5;
  let currentStep = 1;
  let maxVisitedStep = 1;

  const stepPanels = Array.from(form.querySelectorAll('.step-panel'));
  const stepperNodes = Array.from(document.querySelectorAll('.stepper-node'));
  const progressFill = document.getElementById('progress-bar-fill');
  const prevBtn = document.getElementById('btn-prev');
  const nextBtn = document.getElementById('btn-next');
  const submitBtn = document.getElementById('btn-submit');
  const stepCounter = document.getElementById('step-counter');
  const formAlert = document.getElementById('form-alert');
  const draftHint = document.getElementById('draft-saved-hint');

  const gradInput = form.querySelector('[name="graduation_year"]');
  if (gradInput) {
    gradInput.max = String(new Date().getFullYear() + 15);
  }

  // Detect referral code (?ref=...) and UTM source
  const urlParams = new URLSearchParams(window.location.search);
  let referralCodeUsed = (urlParams.get('ref') || '').trim().toUpperCase();
  let utmSource = (urlParams.get('utm_source') || '').trim();
  try {
    if (!referralCodeUsed) {
      referralCodeUsed = sessionStorage.getItem('researko_ref_code') || '';
    } else {
      sessionStorage.setItem('researko_ref_code', referralCodeUsed);
    }
    if (!utmSource) {
      utmSource = sessionStorage.getItem('researko_utm_source') || '';
    }
  } catch (_) {}

  const referralBanner = document.getElementById('referral-banner');
  if (referralBanner && referralCodeUsed) {
    referralBanner.textContent = `Invited via referral code: ${referralCodeUsed}`;
    referralBanner.classList.remove('hidden');
  }

  // Show conditional "Other research domain" field when "Other" is checked
  const otherCheckbox = form.querySelector('input[name="research_domains"][value="other"]');
  const otherDomainGroup = document.getElementById('other-domain-group');
  function syncOtherDomainVisibility() {
    if (!otherCheckbox || !otherDomainGroup) return;
    otherDomainGroup.classList.toggle('hidden', !otherCheckbox.checked);
  }
  if (otherCheckbox) {
    otherCheckbox.addEventListener('change', syncOtherDomainVisibility);
  }

  // Auto-populate Step 2 academic_institution from Step 1 university_institution if blank
  const primaryInst = form.querySelector('[name="university_institution"]');
  const academicInst = form.querySelector('[name="academic_institution"]');
  if (primaryInst && academicInst) {
    let academicEditedManually = false;
    academicInst.addEventListener('input', () => {
      academicEditedManually = academicInst.value.trim().length > 0;
    });
    primaryInst.addEventListener('blur', () => {
      if (!academicEditedManually && !academicInst.value.trim()) {
        academicInst.value = primaryInst.value;
      }
    });
  }

  function showAlert(message) {
    if (!formAlert) return;
    formAlert.textContent = message;
    formAlert.classList.remove('hidden');
    formAlert.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  function hideAlert() {
    if (!formAlert) return;
    formAlert.textContent = '';
    formAlert.classList.add('hidden');
  }

  function renderStep(step) {
    currentStep = step;
    if (step > maxVisitedStep) maxVisitedStep = step;

    stepPanels.forEach((panel) => {
      const panelStep = Number(panel.dataset.step);
      panel.classList.toggle('active', panelStep === step);
    });

    stepperNodes.forEach((node) => {
      const nodeStep = Number(node.dataset.step);
      node.classList.toggle('active', nodeStep === step);
      node.classList.toggle('completed', nodeStep < step || (nodeStep <= maxVisitedStep && nodeStep !== step));
      if (nodeStep === step) {
        node.setAttribute('aria-current', 'step');
      } else {
        node.removeAttribute('aria-current');
      }
    });

    if (progressFill) {
      progressFill.style.width = `${(step / totalSteps) * 100}%`;
    }
    if (stepCounter) {
      stepCounter.textContent = `Step ${step} of ${totalSteps}`;
    }

    prevBtn.classList.toggle('hidden', step === 1);
    nextBtn.classList.toggle('hidden', step === totalSteps);
    submitBtn.classList.toggle('hidden', step !== totalSteps);

    saveDraft();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function collectFormPayload() {
    const getVal = (name) => {
      const el = form.querySelector(`[name="${name}"]`);
      return el ? el.value.trim() : '';
    };
    const gradRaw = getVal('graduation_year');

    return {
      // Step 1
      full_name: getVal('full_name'),
      email: getVal('email').toLowerCase(),
      country: getVal('country'),
      city: getVal('city'),
      university_institution: getVal('university_institution'),
      current_role: getVal('current_role'),
      // Step 2
      education_level: getVal('education_level'),
      degree: getVal('degree'),
      department: getVal('department'),
      academic_institution: getVal('academic_institution') || getVal('university_institution'),
      graduation_year: gradRaw ? Number(gradRaw) : null,
      academic_status: getVal('academic_status'),
      // Step 3
      research_domains: Array.from(
        form.querySelectorAll('input[name="research_domains"]:checked')
      ).map((el) => el.value),
      other_research_domain: getVal('other_research_domain'),
      specific_topics: getVal('specific_topics'),
      keywords: getVal('keywords'),
      current_project: getVal('current_project'),
      // Step 4
      participation_preferences: Array.from(
        form.querySelectorAll('input[name="participation_preferences"]:checked')
      ).map((el) => el.value),
      biggest_challenge: getVal('biggest_challenge'),
      // Step 5
      linkedin_url: getVal('linkedin_url'),
      google_scholar_url: getVal('google_scholar_url'),
      orcid_id: getVal('orcid_id'),
      personal_website: getVal('personal_website'),
      github_url: getVal('github_url'),
      discovery_source: getVal('discovery_source'),
      most_excited_feature: getVal('most_excited_feature'),
      receive_updates: Boolean(form.querySelector('[name="receive_updates"]')?.checked),
      privacy_consent: Boolean(form.querySelector('[name="privacy_consent"]')?.checked),
      referral_code_used: referralCodeUsed,
      source_utm: utmSource,
    };
  }

  function saveDraft() {
    try {
      const payload = collectFormPayload();
      payload._step = currentStep;
      sessionStorage.setItem(DRAFT_KEY, JSON.stringify(payload));
      if (draftHint) draftHint.textContent = 'Progress saved in this browser session';
    } catch (_) {}
  }

  function restoreDraft() {
    try {
      const raw = sessionStorage.getItem(DRAFT_KEY);
      if (!raw) return;
      const draft = JSON.parse(raw);
      Object.entries(draft).forEach(([key, val]) => {
        if (key === '_step' || val === null || val === undefined) return;
        if (Array.isArray(val)) {
          val.forEach((v) => {
            const box = form.querySelector(`input[name="${key}"][value="${CSS.escape(v)}"]`);
            if (box) box.checked = true;
          });
          return;
        }
        const el = form.querySelector(`[name="${key}"]`);
        if (!el) return;
        if (el.type === 'checkbox') {
          el.checked = Boolean(val);
        } else {
          el.value = val;
        }
      });
      syncOtherDomainVisibility();
    } catch (_) {}
  }

  function applyServerErrors(errors) {
    if (!errors || typeof errors !== 'object') return;
    const stepMap = {
      full_name: 1,
      email: 1,
      country: 1,
      city: 1,
      university_institution: 1,
      current_role: 1,
      education_level: 2,
      degree: 2,
      department: 2,
      academic_institution: 2,
      graduation_year: 2,
      academic_status: 2,
      research_domains: 3,
      other_research_domain: 3,
      specific_topics: 3,
      keywords: 3,
      current_project: 3,
      participation_preferences: 4,
      biggest_challenge: 4,
      linkedin_url: 5,
      google_scholar_url: 5,
      orcid_id: 5,
      personal_website: 5,
      github_url: 5,
      discovery_source: 5,
      most_excited_feature: 5,
      privacy_consent: 5,
      source_utm: 5,
    };

    let earliestStep = currentStep;
    Object.entries(errors).forEach(([field, msgs]) => {
      const msg = Array.isArray(msgs) ? msgs[0] : String(msgs);
      window.ResearkoValidation.setFieldError(field, msg);
      if (stepMap[field] && stepMap[field] < earliestStep) {
        earliestStep = stepMap[field];
      }
    });

    if (earliestStep !== currentStep) {
      renderStep(earliestStep);
    }
  }

  nextBtn.addEventListener('click', () => {
    hideAlert();
    if (!window.ResearkoValidation.validateStep(currentStep, form)) {
      return;
    }
    if (currentStep < totalSteps) {
      renderStep(currentStep + 1);
    }
  });

  prevBtn.addEventListener('click', () => {
    hideAlert();
    if (currentStep > 1) {
      renderStep(currentStep - 1);
    }
  });

  stepperNodes.forEach((node) => {
    node.addEventListener('click', () => {
      const targetStep = Number(node.dataset.step);
      if (targetStep < currentStep || targetStep <= maxVisitedStep) {
        if (targetStep > currentStep) {
          for (let step = currentStep; step < targetStep; step += 1) {
            if (!window.ResearkoValidation.validateStep(step, form)) {
              renderStep(step);
              return;
            }
          }
        }
        hideAlert();
        renderStep(targetStep);
      }
    });
  });

  form.addEventListener('change', saveDraft);
  form.addEventListener('input', (e) => {
    const name = e.target && e.target.name;
    if (name) window.ResearkoValidation.setFieldError(name, '');
    saveDraft();
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    hideAlert();

    if (!window.ResearkoValidation.validateStep(totalSteps, form)) {
      return;
    }

    const originalText = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.setAttribute('aria-busy', 'true');
    submitBtn.textContent = 'Submitting registration...';

    const payload = collectFormPayload();

    try {
      const response = await fetch('/api/waitlist/register/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        showAlert(data.detail || 'Could not complete registration. Please check your entries.');
        applyServerErrors(data.errors);
        submitBtn.disabled = false;
        submitBtn.removeAttribute('aria-busy');
        submitBtn.innerHTML = originalText;
        return;
      }

      try {
        sessionStorage.removeItem(DRAFT_KEY);
        sessionStorage.removeItem('researko_ref_code');
        sessionStorage.setItem('researko_last_confirmation', JSON.stringify(data));
      } catch (_) {}

      const nextUrl = `/success.html?id=${encodeURIComponent(data.registration_id)}&token=${encodeURIComponent(data.access_token)}`;
      window.location.href = nextUrl;
    } catch (_) {
      showAlert('Network error while connecting to Researko servers. Please try again.');
      submitBtn.disabled = false;
      submitBtn.innerHTML = originalText;
    }
  });

  let initialStep = 1;
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY);
    if (raw) {
      const draft = JSON.parse(raw);
      initialStep = Math.min(totalSteps, Math.max(1, Number(draft._step) || 1));
    }
  } catch (_) {}

  restoreDraft();
  maxVisitedStep = initialStep;
  renderStep(initialStep);
})();
