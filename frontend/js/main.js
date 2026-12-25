/* ==========================================================================
   Researko — Core Site Interactions, Scroll Reveals & Research Network
   ========================================================================== */

(function () {
  'use strict';

  // Enable progressive reveal animations only when JS is active
  document.documentElement.classList.add('js-anim');

  // Persist referral code (?ref=...) across pages so landing visitors carry it to waitlist
  const params = new URLSearchParams(window.location.search);
  const refParam = (params.get('ref') || '').trim().toUpperCase();
  if (refParam) {
    try {
      sessionStorage.setItem('researko_ref_code', refParam);
    } catch (_) {}
  }
  const utmParam = (params.get('utm_source') || '').trim();
  if (utmParam) {
    try {
      sessionStorage.setItem('researko_utm_source', utmParam);
    } catch (_) {}
  }

  // Scroll-progress bar & sticky navbar elevation
  const navbar = document.querySelector('.navbar');
  const scrollBar = document.getElementById('scroll-progress-bar');
  if (navbar || scrollBar) {
    const updateScrollUI = () => {
      if (navbar) navbar.classList.toggle('scrolled', window.scrollY > 12);
      if (scrollBar) {
        const docHeight = document.documentElement.scrollHeight - window.innerHeight;
        const pct = docHeight > 0 ? Math.min(100, (window.scrollY / docHeight) * 100) : 0;
        scrollBar.style.width = `${pct.toFixed(2)}%`;
      }
    };
    updateScrollUI();
    window.addEventListener('scroll', updateScrollUI, { passive: true });
  }

  // Mobile navigation drawer
  const navToggle = document.getElementById('nav-toggle');
  const mobileDrawer = document.getElementById('mobile-drawer');
  if (navToggle && mobileDrawer) {
    const closeDrawer = (restoreFocus = false) => {
      mobileDrawer.classList.remove('open');
      mobileDrawer.setAttribute('aria-hidden', 'true');
      navToggle.setAttribute('aria-expanded', 'false');
      if (restoreFocus) navToggle.focus();
    };

    mobileDrawer.setAttribute('aria-hidden', 'true');

    navToggle.addEventListener('click', () => {
      const isOpen = mobileDrawer.classList.toggle('open');
      mobileDrawer.setAttribute('aria-hidden', String(!isOpen));
      navToggle.setAttribute('aria-expanded', String(isOpen));
    });

    mobileDrawer.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => closeDrawer(false));
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && mobileDrawer.classList.contains('open')) {
        closeDrawer(true);
      }
    });

    document.addEventListener('click', (event) => {
      if (!mobileDrawer.classList.contains('open')) return;
      if (mobileDrawer.contains(event.target) || navToggle.contains(event.target)) return;
      closeDrawer(false);
    });

    window.addEventListener('resize', () => {
      if (window.innerWidth > 1080 && mobileDrawer.classList.contains('open')) {
        closeDrawer(false);
      }
    });
  }

  // Scroll-triggered staggered reveal animations
  const revealTargets = document.querySelectorAll(
    '.section-header, .ecosystem-stage, .card, .module-card, .process-step, .audience-card, .cta-banner, .faq-item'
  );
  if (revealTargets.length) {
    // Assign sibling stagger delays inside grids/lists
    const parentGroups = new Map();
    revealTargets.forEach((el) => {
      el.setAttribute('data-reveal', '');
      const parent = el.parentElement;
      const idx = parentGroups.get(parent) || 0;
      el.style.setProperty('--reveal-delay', `${Math.min(idx * 75, 420)}ms`);
      parentGroups.set(parent, idx + 1);
    });

    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add('revealed');
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12, rootMargin: '0px 0px -36px 0px' }
      );
      revealTargets.forEach((el) => observer.observe(el));
    } else {
      revealTargets.forEach((el) => el.classList.add('revealed'));
    }
  }

  // Interactive mouse spotlight & subtle 3D perspective tilt on cards
  const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  document.querySelectorAll('.card, .module-card, .process-step, .audience-card, .hero-visual').forEach((card) => {
    card.addEventListener('pointermove', (e) => {
      const rect = card.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      card.style.setProperty('--mx', `${x}px`);
      card.style.setProperty('--my', `${y}px`);

      if (!reducedMotionQuery.matches && (card.classList.contains('hero-visual') || card.classList.contains('module-card'))) {
        const rx = ((0.5 - y / rect.height) * 5).toFixed(2);
        const ry = ((x / rect.width - 0.5) * 6).toFixed(2);
        card.style.setProperty('--rx', `${rx}deg`);
        card.style.setProperty('--ry', `${ry}deg`);
        card.classList.add('tilting');
      }
    });

    card.addEventListener('pointerleave', () => {
      card.classList.remove('tilting');
      card.style.removeProperty('--rx');
      card.style.removeProperty('--ry');
    });
  });

  // Interactive 7-Pillar Feature Stage
  const stage = document.getElementById('ecosystem-stage');
  if (stage) {
    const tabs = Array.from(stage.querySelectorAll('.pillar-tab'));
    const panels = Array.from(stage.querySelectorAll('.stage-panel'));
    let activeIdx = 0;
    let autoTimer = null;
    let userPaused = false;

    const activatePillar = (idx) => {
      activeIdx = idx;
      tabs.forEach((t, i) => {
        const isActive = i === idx;
        t.classList.toggle('active', isActive);
        t.setAttribute('aria-selected', String(isActive));
      });
      panels.forEach((p, i) => {
        p.classList.toggle('active', i === idx);
      });
    };

    tabs.forEach((tab, idx) => {
      tab.addEventListener('click', () => {
        userPaused = true;
        clearInterval(autoTimer);
        activatePillar(idx);
      });
    });

    stage.addEventListener('pointerenter', () => clearInterval(autoTimer));
    stage.addEventListener('pointerleave', () => {
      if (!userPaused && !reducedMotionQuery.matches) {
        autoTimer = setInterval(() => activatePillar((activeIdx + 1) % tabs.length), 5200);
      }
    });

    if (!reducedMotionQuery.matches && tabs.length) {
      autoTimer = setInterval(() => activatePillar((activeIdx + 1) % tabs.length), 5200);
    }
  }

  // FAQ Accordion
  const syncOpenFaqHeights = () => {
    document.querySelectorAll('.faq-item.open .faq-panel').forEach((panel) => {
      panel.style.maxHeight = panel.scrollHeight + 'px';
    });
  };
  syncOpenFaqHeights();
  window.addEventListener('resize', syncOpenFaqHeights);

  document.querySelectorAll('.faq-item').forEach((item) => {
    const trigger = item.querySelector('.faq-trigger');
    const panel = item.querySelector('.faq-panel');
    if (!trigger || !panel) return;

    trigger.addEventListener('click', () => {
      const isOpen = item.classList.contains('open');

      document.querySelectorAll('.faq-item.open').forEach((openItem) => {
        if (openItem !== item) {
          openItem.classList.remove('open');
          const openBtn = openItem.querySelector('.faq-trigger');
          const openPanel = openItem.querySelector('.faq-panel');
          if (openBtn) openBtn.setAttribute('aria-expanded', 'false');
          if (openPanel) openPanel.style.maxHeight = null;
        }
      });

      if (isOpen) {
        item.classList.remove('open');
        trigger.setAttribute('aria-expanded', 'false');
        panel.style.maxHeight = null;
      } else {
        item.classList.add('open');
        trigger.setAttribute('aria-expanded', 'true');
        panel.style.maxHeight = panel.scrollHeight + 'px';
      }
    });
  });

  // Interactive Animated Research Network Canvas (Hero Section)
  const canvas = document.getElementById('research-network-canvas');
  if (canvas) {
    const ctx = canvas.getContext('2d');
    const labels = [
      'AI & ML',
      'Biotech',
      'Climate',
      'Robotics',
      'Quantum',
      'Neuroscience',
      'Economics',
      'Medicine',
      'Data Science',
    ];
    let nodes = [];
    let pulses = [];
    let width = 0;
    let height = 0;
    let animationId = null;
    const pointer = { x: null, y: null, active: false };

    const container = canvas.parentElement;
    container.addEventListener('pointermove', (e) => {
      const rect = container.getBoundingClientRect();
      pointer.x = e.clientX - rect.left;
      pointer.y = e.clientY - rect.top;
      pointer.active = true;
    });
    container.addEventListener('pointerleave', () => {
      pointer.active = false;
    });

    function resizeCanvas() {
      const rect = container.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      if (!nodes.length) {
        const count = 26;
        for (let i = 0; i < count; i++) {
          const isPrimary = i < labels.length;
          nodes.push({
            x: Math.random() * width,
            y: Math.random() * height,
            vx: (Math.random() - 0.5) * 0.45,
            vy: (Math.random() - 0.5) * 0.45,
            radius: isPrimary ? 4.6 : 2.3,
            color: i % 3 === 0 ? '#38bdf8' : i % 3 === 1 ? '#818cf8' : '#34d399',
            label: isPrimary ? labels[i] : null,
            phase: Math.random() * Math.PI * 2,
          });
        }
      }
    }

    function drawNetwork(time) {
      ctx.clearRect(0, 0, width, height);
      const isLight = document.documentElement.getAttribute('data-theme') === 'light';
      const edgeStrokeBase = isLight ? '79, 70, 229' : '129, 140, 248';
      const pointerStrokeBase = isLight ? '2, 132, 199' : '56, 189, 248';
      const labelColor = isLight ? 'rgba(15, 23, 42, 0.85)' : 'rgba(226, 232, 240, 0.84)';
      const haloColor = isLight ? 'rgba(2, 132, 199, 0.14)' : 'rgba(56, 189, 248, 0.12)';
      const packetColor = isLight ? '#0284c7' : '#38bdf8';

      for (const n of nodes) {
        // Gentle pointer attraction/orbit when hovering
        if (pointer.active && pointer.x !== null) {
          const dx = pointer.x - n.x;
          const dy = pointer.y - n.y;
          const dist = Math.hypot(dx, dy);
          if (dist > 36 && dist < 160) {
            n.x += (dx / dist) * 0.32;
            n.y += (dy / dist) * 0.32;
          }
        }

        n.x += n.vx;
        n.y += n.vy;
        if (n.x < 18 || n.x > width - 18) n.vx *= -1;
        if (n.y < 18 || n.y > height - 18) n.vy *= -1;
        n.x = Math.max(18, Math.min(width - 18, n.x));
        n.y = Math.max(18, Math.min(height - 18, n.y));
      }

      const maxDist = 150;
      const activeEdges = [];
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const dx = nodes[i].x - nodes[j].x;
          const dy = nodes[i].y - nodes[j].y;
          const dist = Math.hypot(dx, dy);
          if (dist < maxDist) {
            activeEdges.push([nodes[i], nodes[j]]);
            const alpha = (1 - dist / maxDist) * 0.38;
            ctx.beginPath();
            ctx.strokeStyle = `rgba(${edgeStrokeBase}, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 1;
            ctx.moveTo(nodes[i].x, nodes[i].y);
            ctx.lineTo(nodes[j].x, nodes[j].y);
            ctx.stroke();
          }
        }

        // Pointer connection highlight
        if (pointer.active && pointer.x !== null) {
          const pDist = Math.hypot(pointer.x - nodes[i].x, pointer.y - nodes[i].y);
          if (pDist < 140) {
            const pAlpha = (1 - pDist / 140) * 0.55;
            ctx.beginPath();
            ctx.strokeStyle = `rgba(${pointerStrokeBase}, ${pAlpha.toFixed(3)})`;
            ctx.lineWidth = 1.25;
            ctx.moveTo(pointer.x, pointer.y);
            ctx.lineTo(nodes[i].x, nodes[i].y);
            ctx.stroke();
          }
        }
      }

      // Spawn & render traveling signal packets along random active edges
      if (activeEdges.length && pulses.length < 7 && Math.random() < 0.08) {
        const edge = activeEdges[Math.floor(Math.random() * activeEdges.length)];
        pulses.push({ a: edge[0], b: edge[1], t: 0, speed: 0.015 + Math.random() * 0.015 });
      }
      pulses = pulses.filter((p) => p.t <= 1);
      for (const p of pulses) {
        const px = p.a.x + (p.b.x - p.a.x) * p.t;
        const py = p.a.y + (p.b.y - p.a.y) * p.t;
        ctx.beginPath();
        ctx.arc(px, py, 2.4, 0, Math.PI * 2);
        ctx.fillStyle = packetColor;
        ctx.fill();
        p.t += p.speed;
      }

      // Draw glowing nodes & labels
      for (const n of nodes) {
        const pulse = 0.5 + 0.5 * Math.sin(time * 0.002 + n.phase);
        if (n.label) {
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius + 5 + pulse * 3.5, 0, Math.PI * 2);
          ctx.fillStyle = haloColor;
          ctx.fill();
        }

        ctx.beginPath();
        ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
        ctx.fillStyle = n.color;
        ctx.fill();

        if (n.label) {
          ctx.font = '600 11px "Plus Jakarta Sans", Inter, sans-serif';
          ctx.fillStyle = labelColor;
          ctx.fillText(n.label, n.x + 9, n.y + 4);
        }
      }

      animationId = window.requestAnimationFrame(drawNetwork);
    }

    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion) {
      drawNetwork(0);
      window.cancelAnimationFrame(animationId);
    } else {
      animationId = window.requestAnimationFrame(drawNetwork);
    }
  }
})();
