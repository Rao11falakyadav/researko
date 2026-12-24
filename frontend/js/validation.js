/* ==========================================================================
   Researko — Client-Side Validation Helpers
   ========================================================================== */

window.ResearkoValidation = (function () {
  'use strict';

  const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  const ORCID_RE = /^(\d{4}-){3}\d{3}[\dX]$/;

  function isValidEmail(email) {
    return EMAIL_RE.test(String(email || '').trim());
  }

  function isValidOptionalUrl(value) {
    const trimmed = String(value || '').trim();
    if (!trimmed) return true;
    try {
      const parsed = new URL(trimmed);
      return parsed.protocol === 'http:' || parsed.protocol === 'https:';
    } catch (_) {
      return false;
    }
  }

  function isValidOptionalOrcid(value) {
    let trimmed = String(value || '').trim();
    if (!trimmed) return true;
    if (trimmed.startsWith('https://orcid.org/') || trimmed.startsWith('http://orcid.org/')) {
      trimmed = trimmed.replace(/\/+$/, '').split('/').pop();
    }
    return ORCID_RE.test(trimmed);
  }

  function setFieldError(fieldName, message) {
    const errorEl = document.querySelector(`[data-error-for="${fieldName}"]`);
    const inputEl = document.querySelector(`[name="${fieldName}"]`);
    if (errorEl) {
      errorEl.textContent = message || '';
    }
    if (inputEl && inputEl.classList.contains('form-control')) {
      inputEl.classList.toggle('invalid', Boolean(message));
    }
    const groupEl = document.querySelector(`[data-error-for="${fieldName}"]`)?.parentElement?.querySelector('.chip-grid, .pref-grid');
    if (groupEl) {
      groupEl.classList.toggle('invalid', Boolean(message));
    }
  }

  function clearStepErrors(stepEl) {
    if (!stepEl) return;
    stepEl.querySelectorAll('.field-error').forEach((el) => {
      el.textContent = '';
    });
    stepEl.querySelectorAll('.invalid').forEach((el) => {
      el.classList.remove('invalid');
    });
  }

  function validateStep(stepNumber, formEl) {
    const stepEl = formEl.querySelector(`.step-panel[data-step="${stepNumber}"]`);
    clearStepErrors(stepEl);
    let valid = true;

    const requireText = (name, label, minLen = 1) => {
      const el = formEl.querySelector(`[name="${name}"]`);
      const val = (el ? el.value : '').trim();
      if (!val || val.length < minLen) {
        setFieldError(name, `Please enter ${label}.`);
        valid = false;
      }
      return val;
    };

    if (stepNumber === 1) {
      requireText('full_name', 'your full name', 2);
      const email = requireText('email', 'a valid email address');
      if (email && !isValidEmail(email)) {
        setFieldError('email', 'Enter a valid email address (e.g., name@university.edu).');
        valid = false;
      }
      requireText('country', 'your country');
      requireText('city', 'your city');
      requireText('university_institution', 'your university or institution');
      requireText('current_role', 'your current role');
    }

    if (stepNumber === 2) {
      requireText('education_level', 'your education level');
      requireText('degree', 'your degree or program');
      requireText('department', 'your department or field');
      requireText('academic_status', 'your academic status');

      const gradInput = formEl.querySelector('[name="graduation_year"]');
      const gradRaw = (gradInput ? gradInput.value : '').trim();
      if (gradRaw) {
        const yearNum = Number(gradRaw);
        const maxYear = new Date().getFullYear() + 15;
        if (!Number.isInteger(yearNum) || yearNum < 1950 || yearNum > maxYear) {
          setFieldError('graduation_year', `Enter a year between 1950 and ${maxYear}.`);
          valid = false;
        }
      }
    }

    if (stepNumber === 3) {
      const checkedDomains = formEl.querySelectorAll('input[name="research_domains"]:checked');
      if (checkedDomains.length === 0) {
        setFieldError('research_domains', 'Select at least one research domain.');
        valid = false;
      }
    }

    if (stepNumber === 4) {
      const checkedPrefs = formEl.querySelectorAll('input[name="participation_preferences"]:checked');
      if (checkedPrefs.length === 0) {
        setFieldError('participation_preferences', 'Select at least one goal for joining Researko.');
        valid = false;
      }
      const challengeEl = formEl.querySelector('[name="biggest_challenge"]');
      const challengeVal = (challengeEl ? challengeEl.value : '').trim();
      if (challengeVal.length < 10) {
        setFieldError('biggest_challenge', 'Please write at least 10 characters describing your challenge.');
        valid = false;
      }
    }

    if (stepNumber === 5) {
      const urlFields = [
        ['linkedin_url', 'LinkedIn URL'],
        ['google_scholar_url', 'Google Scholar URL'],
        ['personal_website', 'Personal website URL'],
        ['github_url', 'GitHub URL'],
      ];
      for (const [name, label] of urlFields) {
        const el = formEl.querySelector(`[name="${name}"]`);
        if (el && !isValidOptionalUrl(el.value)) {
          setFieldError(name, `Enter a valid ${label} starting with https:// or http://.`);
          valid = false;
        }
      }

      const orcidEl = formEl.querySelector('[name="orcid_id"]');
      if (orcidEl && !isValidOptionalOrcid(orcidEl.value)) {
        setFieldError('orcid_id', 'Enter a valid ORCID iD (e.g., 0000-0002-1825-0097).');
        valid = false;
      }

      requireText('discovery_source', 'how you discovered Researko');
      requireText('most_excited_feature', 'which feature excites you most');

      const consentEl = formEl.querySelector('[name="privacy_consent"]');
      if (!consentEl || !consentEl.checked) {
        setFieldError('privacy_consent', 'Please agree to the Privacy Policy to continue.');
        valid = false;
      }
    }

    return valid;
  }

  return {
    validateStep,
    setFieldError,
    clearStepErrors,
  };
})();
