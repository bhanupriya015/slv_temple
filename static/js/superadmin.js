/**
 * SLV Temple Consultancy — Dashboard JavaScript
 * Handles: Sidebar, Search, Notifications, Charts, Micro-interactions
 */

'use strict';

/* ═══════════════════════════════════════════════════════════
   SIDEBAR
   ═══════════════════════════════════════════════════════════ */
const SLVSidebar = (() => {
  const sidebar = document.getElementById('sidebar');
  const mainWrap = document.getElementById('dashMain');
  const overlay = document.getElementById('sidebarOverlay');
  const toggleBtn = document.getElementById('sidebarToggle');
  const mobileMenuBtn = document.getElementById('mobileMenuBtn');

  const COLLAPSED_KEY = 'slv_sidebar_collapsed';

  function isCollapsed() {
    return sidebar && sidebar.classList.contains('collapsed');
  }

  function collapse() {
    if (!sidebar) return;
    sidebar.classList.add('collapsed');
    mainWrap && mainWrap.classList.add('sidebar-collapsed');
    localStorage.setItem(COLLAPSED_KEY, '1');
  }

  function expand() {
    if (!sidebar) return;
    sidebar.classList.remove('collapsed');
    mainWrap && mainWrap.classList.remove('sidebar-collapsed');
    localStorage.setItem(COLLAPSED_KEY, '0');
  }

  function toggle() {
    isCollapsed() ? expand() : collapse();
  }

  function openMobile() {
    if (!sidebar) return;
    sidebar.classList.add('mobile-open');
    overlay && overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
  }

  function closeMobile() {
    if (!sidebar) return;
    sidebar.classList.remove('mobile-open');
    overlay && overlay.classList.remove('active');
    document.body.style.overflow = '';
  }

  function init() {
    // Restore collapsed state
    if (localStorage.getItem(COLLAPSED_KEY) === '1') {
      collapse();
    }

    // Desktop toggle
    toggleBtn && toggleBtn.addEventListener('click', toggle);

    // Mobile open
    mobileMenuBtn && mobileMenuBtn.addEventListener('click', openMobile);

    // Close on overlay click
    overlay && overlay.addEventListener('click', closeMobile);

    // Auto-close sidebar on mobile when nav item clicked
    document.querySelectorAll('.sidebar .nav-item[href]').forEach(item => {
      item.addEventListener('click', () => {
        if (window.innerWidth <= 768) {
          closeMobile();
        }
      });
    });

    // Active nav highlighting
    const currentPath = window.location.pathname;
    document.querySelectorAll('.nav-item[href]').forEach(item => {
      if (item.getAttribute('href') === currentPath ||
          (currentPath.startsWith(item.getAttribute('href')) && item.getAttribute('href') !== '/')) {
        item.classList.add('active');
      }
    });
  }

  return { init, toggle, openMobile, closeMobile };
})();


/* ═══════════════════════════════════════════════════════════
   PROFILE DROPDOWN
   ═══════════════════════════════════════════════════════════ */
const SLVDropdown = (() => {
  function init() {
    document.querySelectorAll('[data-dropdown]').forEach(trigger => {
      trigger.addEventListener('click', (e) => {
        e.stopPropagation();
        const wrap = trigger.closest('.profile-dropdown-wrap') || trigger.parentElement;
        const isOpen = wrap.classList.contains('open');
        // Close all dropdowns
        document.querySelectorAll('.profile-dropdown-wrap.open').forEach(d => d.classList.remove('open'));
        if (!isOpen) wrap.classList.add('open');
      });
    });

    document.addEventListener('click', () => {
      document.querySelectorAll('.profile-dropdown-wrap.open').forEach(d => d.classList.remove('open'));
    });
  }
  return { init };
})();


/* ═══════════════════════════════════════════════════════════
   NOTIFICATION PANEL
   ═══════════════════════════════════════════════════════════ */
const SLVNotifications = (() => {
  const panel = document.getElementById('notifPanel');
  const trigger = document.getElementById('notifBtn');
  let isOpen = false;

  function open() {
    if (!panel) return;
    panel.classList.add('active');
    isOpen = true;
  }

  function close() {
    if (!panel) return;
    panel.classList.remove('active');
    isOpen = false;
  }

  function toggle() {
    isOpen ? close() : open();
  }

  function init() {
    trigger && trigger.addEventListener('click', (e) => {
      e.stopPropagation();
      toggle();
    });
    document.addEventListener('click', (e) => {
      if (panel && !panel.contains(e.target) && e.target !== trigger) {
        close();
      }
    });

    // Mark as read
    document.querySelectorAll('.notif-item.unread').forEach(item => {
      item.addEventListener('click', () => {
        item.classList.remove('unread');
        updateBadge();
      });
    });

    // Mark all read
    const markAllBtn = document.getElementById('markAllRead');
    markAllBtn && markAllBtn.addEventListener('click', () => {
      document.querySelectorAll('.notif-item.unread').forEach(i => i.classList.remove('unread'));
      updateBadge();
    });
  }

  function updateBadge() {
    const count = document.querySelectorAll('.notif-item.unread').length;
    const badge = document.querySelector('.notif-dot');
    const countBadge = document.querySelector('.notif-count');
    if (badge) badge.style.display = count > 0 ? 'block' : 'none';
    if (countBadge) countBadge.textContent = count > 0 ? count : '';
  }

  return { init, open, close };
})();


/* ═══════════════════════════════════════════════════════════
   GLOBAL SEARCH
   ═══════════════════════════════════════════════════════════ */
const SLVSearch = (() => {
  const input = document.getElementById('globalSearch');
  const dropdown = document.getElementById('searchDropdown');

  function init() {
    if (!input) return;

    input.addEventListener('focus', () => {
      dropdown && dropdown.classList.add('active');
    });

    input.addEventListener('input', () => {
      const val = input.value.trim();
      if (val.length > 0) {
        dropdown && dropdown.classList.add('active');
        // Filter items
        filterResults(val);
      } else {
        dropdown && dropdown.classList.remove('active');
      }
    });

    document.addEventListener('click', (e) => {
      if (!input.contains(e.target) && dropdown && !dropdown.contains(e.target)) {
        dropdown.classList.remove('active');
      }
    });

    // Keyboard shortcut: Ctrl+K / Cmd+K
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        input.focus();
        input.select();
        dropdown && dropdown.classList.add('active');
      }
      if (e.key === 'Escape') {
        input.blur();
        dropdown && dropdown.classList.remove('active');
      }
    });
  }

  function filterResults(query) {
    if (!dropdown) return;
    const items = dropdown.querySelectorAll('.search-result-item');
    items.forEach(item => {
      const text = item.textContent.toLowerCase();
      item.style.display = text.includes(query.toLowerCase()) ? 'flex' : 'none';
    });
  }

  return { init };
})();


/* ═══════════════════════════════════════════════════════════
   MODALS
   ═══════════════════════════════════════════════════════════ */
const SLVModal = (() => {
  function open(id) {
    const overlay = document.getElementById(id);
    if (!overlay) return;
    overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
  }

  function close(id) {
    const overlay = id ? document.getElementById(id) : document.querySelector('.modal-overlay.active');
    if (!overlay) return;
    overlay.classList.remove('active');
    document.body.style.overflow = '';
  }

  function init() {
    // Open triggers
    document.querySelectorAll('[data-modal-open]').forEach(btn => {
      btn.addEventListener('click', () => open(btn.dataset.modalOpen));
    });

    // Close triggers
    document.querySelectorAll('[data-modal-close], .modal-close').forEach(btn => {
      btn.addEventListener('click', () => {
        const target = btn.dataset.modalClose || btn.closest('.modal-overlay')?.id;
        close(target);
      });
    });

    // Close on overlay click
    document.querySelectorAll('.modal-overlay').forEach(overlay => {
      overlay.addEventListener('click', (e) => {
        if (e.target === overlay) close(overlay.id);
      });
    });

    // Escape key
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') close();
    });
  }

  return { init, open, close };
})();


/* ═══════════════════════════════════════════════════════════
   DRAWERS
   ═══════════════════════════════════════════════════════════ */
const SLVDrawer = (() => {
  function open(id) {
    const overlay = document.getElementById(id);
    if (!overlay) return;
    overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
  }

  function close(id) {
    const overlay = id ? document.getElementById(id) : document.querySelector('.drawer-overlay.active');
    if (!overlay) return;
    overlay.classList.remove('active');
    document.body.style.overflow = '';
  }

  function init() {
    document.querySelectorAll('[data-drawer-open]').forEach(btn => {
      btn.addEventListener('click', () => open(btn.dataset.drawerOpen));
    });
    document.querySelectorAll('[data-drawer-close]').forEach(btn => {
      btn.addEventListener('click', () => {
        const target = btn.dataset.drawerClose || btn.closest('.drawer-overlay')?.id;
        close(target);
      });
    });
    document.querySelectorAll('.drawer-overlay').forEach(overlay => {
      overlay.addEventListener('click', (e) => {
        if (e.target === overlay) close(overlay.id);
      });
    });
  }

  return { init, open, close };
})();


/* ═══════════════════════════════════════════════════════════
   TOAST SYSTEM
   ═══════════════════════════════════════════════════════════ */
const SLVToast = (() => {
  function show({ type = 'info', title, msg, duration = 4000 }) {
    const stack = document.getElementById('toastStack');
    if (!stack) return;

    const icons = {
      success: '<svg viewBox="0 0 24 24"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
      error:   '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
      warning: '<svg viewBox="0 0 24 24"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
      info:    '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    };

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
      <div class="toast-icon">${icons[type] || icons.info}</div>
      <div class="toast-text">
        ${title ? `<div class="toast-title">${title}</div>` : ''}
        ${msg ? `<div class="toast-msg">${msg}</div>` : ''}
      </div>
      <div class="toast-close" onclick="this.parentElement.remove()">
        <svg viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      </div>
    `;
    stack.appendChild(toast);

    if (duration > 0) {
      setTimeout(() => {
        toast.classList.add('leaving');
        setTimeout(() => toast.remove(), 300);
      }, duration);
    }
  }

  // Convert Django flash messages to toasts
  function processDjangoMessages() {
    document.querySelectorAll('.flash-message').forEach(msg => {
      const type = msg.dataset.type || 'info';
      const text = msg.querySelector('.flash-text')?.textContent || msg.textContent.trim();
      show({ type, msg: text });
      msg.remove();
    });
  }

  return { show, processDjangoMessages };
})();


/* ═══════════════════════════════════════════════════════════
   TABS
   ═══════════════════════════════════════════════════════════ */
const SLVTabs = (() => {
  function init(containerSelector = '.tabs') {
    document.querySelectorAll(containerSelector).forEach(tabs => {
      tabs.querySelectorAll('.tab-item[data-target]').forEach(tab => {
        tab.addEventListener('click', () => {
          const targetId = tab.dataset.target;
          const targetContent = document.getElementById(targetId);
          if (!targetContent) return;

          tabs.querySelectorAll('.tab-item').forEach(t => t.classList.remove('active'));
          tab.classList.add('active');

          // Hide all tab panels in parent container
          const panel = tabs.closest('[data-tabs-parent]') || document;
          panel.querySelectorAll('[data-tab-panel]').forEach(p => p.classList.add('hidden'));
          targetContent.classList.remove('hidden');
        });
      });
    });
  }
  return { init };
})();


/* ═══════════════════════════════════════════════════════════
   DATA TABLE
   ═══════════════════════════════════════════════════════════ */
const SLVTable = (() => {
  function init(tableId) {
    const table = document.getElementById(tableId);
    if (!table) return;

    // Auto-inject data-label for mobile responsive table-to-card view
    const headers = Array.from(table.querySelectorAll('thead th')).map(th => {
      // Get text node content only, ignoring internal spans like sort-icon
      return Array.from(th.childNodes)
        .filter(node => node.nodeType === Node.TEXT_NODE)
        .map(node => node.textContent.trim())
        .join('');
    });
    
    table.querySelectorAll('tbody tr').forEach(row => {
      Array.from(row.cells).forEach((cell, index) => {
        if (headers[index] && headers[index].trim() !== '') {
          cell.setAttribute('data-label', headers[index]);
        }
      });
    });

    // Sort columns
    table.querySelectorAll('th[data-sortable]').forEach(th => {
      th.addEventListener('click', () => {
        const col = th.cellIndex;
        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));
        const asc = th.classList.toggle('sorted-asc');
        th.classList.toggle('sorted-desc', !asc);

        table.querySelectorAll('th').forEach(t => {
          if (t !== th) { t.classList.remove('sorted-asc', 'sorted-desc', 'sorted'); }
        });
        th.classList.add('sorted');

        rows.sort((a, b) => {
          const aVal = a.cells[col]?.textContent.trim() || '';
          const bVal = b.cells[col]?.textContent.trim() || '';
          return asc ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
        });
        rows.forEach(r => tbody.appendChild(r));
      });
    });

    // Select all
    const checkAll = table.querySelector('.check-all');
    const checkRows = table.querySelectorAll('.check-row');
    checkAll && checkAll.addEventListener('change', () => {
      checkRows.forEach(c => c.checked = checkAll.checked);
    });

    // Search
    const searchInput = document.querySelector(`[data-table-search="${tableId}"]`);
    searchInput && searchInput.addEventListener('input', () => {
      const q = searchInput.value.toLowerCase();
      table.querySelectorAll('tbody tr').forEach(row => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(q) ? '' : 'none';
      });
    });
  }

  return { init };
})();


/* ═══════════════════════════════════════════════════════════
   CHARTS (Chart.js)
   ═══════════════════════════════════════════════════════════ */
const SLVCharts = (() => {
  const GREEN   = '#2D5A3D';
  const GREEN2  = '#3D7A55';
  const GOLD    = '#C9A24B';
  const GOLD2   = '#E8C878';
  const BEIGE   = '#EDE4D0';
  const CREAM   = '#FBF8F2';

  const defaultOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: '#1C1610',
        titleColor: '#E8C878',
        bodyColor: '#FBF8F2',
        padding: 12,
        cornerRadius: 10,
        displayColors: false,
        titleFont: { family: "'Cormorant Garamond', serif", size: 14, weight: '600' },
        bodyFont: { family: "'Inter', sans-serif", size: 13 },
      }
    },
    scales: {
      x: {
        grid: { color: BEIGE, drawBorder: false },
        ticks: { color: '#9A8878', font: { family: "'Inter', sans-serif", size: 11 } }
      },
      y: {
        grid: { color: BEIGE, drawBorder: false },
        ticks: { color: '#9A8878', font: { family: "'Inter', sans-serif", size: 11 } }
      }
    }
  };

  function initBookingsChart(canvasId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return;
    const labels = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const data   = [38, 52, 61, 45, 70, 88, 76, 95, 82, 110, 98, 124];
    new Chart(canvas, {
      type: 'bar',
      data: {
        labels,
        datasets: [{
          label: 'Bookings',
          data,
          backgroundColor: (ctx) => {
            const g = ctx.chart.ctx.createLinearGradient(0, 0, 0, 280);
            g.addColorStop(0, 'rgba(45,90,61,0.85)');
            g.addColorStop(1, 'rgba(45,90,61,0.15)');
            return g;
          },
          borderRadius: 8,
          borderSkipped: false,
          hoverBackgroundColor: GOLD,
        }]
      },
      options: { ...defaultOptions }
    });
  }

  function initRevenueChart(canvasId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return;
    const labels = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    new Chart(canvas, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Revenue',
            data: [48000,62000,55000,78000,92000,115000,98000,130000,118000,145000,138000,162000],
            borderColor: GREEN,
            backgroundColor: (ctx) => {
              const g = ctx.chart.ctx.createLinearGradient(0, 0, 0, 280);
              g.addColorStop(0, 'rgba(45,90,61,0.15)');
              g.addColorStop(1, 'rgba(45,90,61,0.01)');
              return g;
            },
            fill: true,
            tension: 0.4,
            borderWidth: 2.5,
            pointRadius: 0,
            pointHoverRadius: 6,
            pointHoverBackgroundColor: GREEN,
            pointHoverBorderColor: '#fff',
            pointHoverBorderWidth: 2,
          },
          {
            label: 'Donations',
            data: [18000,24000,19000,32000,28000,45000,38000,52000,47000,60000,55000,68000],
            borderColor: GOLD,
            backgroundColor: 'transparent',
            fill: false,
            tension: 0.4,
            borderWidth: 2,
            borderDash: [6,4],
            pointRadius: 0,
            pointHoverRadius: 5,
            pointHoverBackgroundColor: GOLD,
            pointHoverBorderColor: '#fff',
            pointHoverBorderWidth: 2,
          }
        ]
      },
      options: { ...defaultOptions }
    });
  }

  function initDoughnutChart(canvasId) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return;
    new Chart(canvas, {
      type: 'doughnut',
      data: {
        labels: ['Devotees','Priests','Temple Admins'],
        datasets: [{
          data: [68, 22, 10],
          backgroundColor: [GREEN, GOLD, '#1A3A2A'],
          borderColor: CREAM,
          borderWidth: 3,
          hoverOffset: 8,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '72%',
        plugins: {
          legend: {
            display: true,
            position: 'bottom',
            labels: {
              color: '#5C5044',
              font: { family: "'Inter', sans-serif", size: 12 },
              padding: 16,
              usePointStyle: true,
              pointStyleWidth: 8,
            }
          },
          tooltip: defaultOptions.plugins.tooltip,
        }
      }
    });
  }

  function initMiniSparkline(canvasId, data, color = GREEN) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return;
    new Chart(canvas, {
      type: 'line',
      data: {
        labels: data.map((_, i) => i),
        datasets: [{
          data,
          borderColor: color,
          backgroundColor: 'transparent',
          borderWidth: 2,
          tension: 0.4,
          pointRadius: 0,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
        scales: {
          x: { display: false },
          y: { display: false }
        },
        animation: { duration: 800, easing: 'easeInOutQuart' }
      }
    });
  }

  function initAll() {
    initBookingsChart('bookingsChart');
    initRevenueChart('revenueChart');
    initDoughnutChart('userBreakdownChart');
    // Sparklines for stat cards
    initMiniSparkline('spark1', [30,42,38,55,48,62,58,72,68,82], GREEN);
    initMiniSparkline('spark2', [12,15,13,18,16,21,19,24,22,27], GOLD);
    initMiniSparkline('spark3', [180,220,195,260,240,290,270,310,295,340], GREEN);
    initMiniSparkline('spark4', [8,12,10,15,13,18,16,21,19,24], GREEN2);
  }

  return { initAll, initBookingsChart, initRevenueChart, initDoughnutChart, initMiniSparkline };
})();


/* ═══════════════════════════════════════════════════════════
   ANIMATED COUNTERS
   ═══════════════════════════════════════════════════════════ */
const SLVCounters = (() => {
  function animate(el, target, duration = 1200) {
    const start = performance.now();
    const from = 0;

    function update(time) {
      const elapsed = time - start;
      const progress = Math.min(elapsed / duration, 1);
      // Ease out quart
      const ease = 1 - Math.pow(1 - progress, 4);
      const current = Math.round(from + (target - from) * ease);
      el.textContent = current.toLocaleString('en-IN');
      if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
  }

  function init() {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const el = entry.target;
          const target = parseInt(el.dataset.count, 10);
          if (!isNaN(target) && !el.dataset.counted) {
            el.dataset.counted = '1';
            animate(el, target);
          }
          observer.unobserve(el);
        }
      });
    }, { threshold: 0.5 });

    document.querySelectorAll('[data-count]').forEach(el => observer.observe(el));
  }

  return { init };
})();


/* ═══════════════════════════════════════════════════════════
   MINI CALENDAR
   ═══════════════════════════════════════════════════════════ */
const SLVCalendar = (() => {
  let current = new Date();

  const months = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const eventDates = [3, 7, 11, 15, 18, 22, 25, 28]; // placeholder event days

  function render(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const year  = current.getFullYear();
    const month = current.getMonth();
    const today = new Date();

    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const daysInPrev  = new Date(year, month, 0).getDate();

    let html = `
      <div class="cal-nav">
        <button class="cal-nav-btn" id="calPrev-${containerId}">
          <svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg>
        </button>
        <div class="cal-month">${months[month]} ${year}</div>
        <button class="cal-nav-btn" id="calNext-${containerId}">
          <svg viewBox="0 0 24 24"><polyline points="9 18 15 12 9 6"/></svg>
        </button>
      </div>
      <div class="cal-grid">
        <div class="cal-dow">Su</div><div class="cal-dow">Mo</div><div class="cal-dow">Tu</div>
        <div class="cal-dow">We</div><div class="cal-dow">Th</div><div class="cal-dow">Fr</div><div class="cal-dow">Sa</div>
    `;

    for (let i = 0; i < firstDay; i++) {
      html += `<div class="cal-day other-month">${daysInPrev - firstDay + i + 1}</div>`;
    }

    for (let d = 1; d <= daysInMonth; d++) {
      const isToday = d === today.getDate() && month === today.getMonth() && year === today.getFullYear();
      const hasEvent = eventDates.includes(d);
      html += `<div class="cal-day${isToday ? ' today' : ''}${hasEvent ? ' has-event' : ''}">${d}</div>`;
    }

    const remaining = 42 - firstDay - daysInMonth;
    for (let i = 1; i <= remaining; i++) {
      html += `<div class="cal-day other-month">${i}</div>`;
    }

    html += `</div>`;
    container.innerHTML = html;

    document.getElementById(`calPrev-${containerId}`)?.addEventListener('click', () => {
      current = new Date(year, month - 1, 1);
      render(containerId);
    });
    document.getElementById(`calNext-${containerId}`)?.addEventListener('click', () => {
      current = new Date(year, month + 1, 1);
      render(containerId);
    });
  }

  return { render };
})();


/* ═══════════════════════════════════════════════════════════
   FLASH MESSAGES
   ═══════════════════════════════════════════════════════════ */
function initFlashMessages() {
  document.querySelectorAll('.flash-close').forEach(btn => {
    btn.addEventListener('click', () => {
      const msg = btn.closest('.flash-message');
      if (msg) {
        msg.style.opacity = '0';
        msg.style.transform = 'translateY(-8px)';
        msg.style.transition = '0.3s ease';
        setTimeout(() => msg.remove(), 300);
      }
    });
  });

  // Auto-dismiss after 5 seconds
  document.querySelectorAll('.flash-message[data-auto-dismiss]').forEach(msg => {
    setTimeout(() => {
      if (msg.isConnected) {
        msg.style.opacity = '0';
        msg.style.transform = 'translateY(-8px)';
        msg.style.transition = '0.3s ease';
        setTimeout(() => msg.remove(), 300);
      }
    }, 5000);
  });
}


/* ═══════════════════════════════════════════════════════════
   SETTINGS TABS
   ═══════════════════════════════════════════════════════════ */
function initSettingsNav() {
  const navItems = document.querySelectorAll('.settings-nav-item');
  navItems.forEach(item => {
    item.addEventListener('click', () => {
      navItems.forEach(n => n.classList.remove('active'));
      item.classList.add('active');
      const target = item.dataset.target;
      document.querySelectorAll('[data-settings-panel]').forEach(panel => {
        panel.classList.toggle('hidden', panel.dataset.settingsPanel !== target);
      });
    });
  });
}


/* ═══════════════════════════════════════════════════════════
   PAGE TRANSITIONS
   ═══════════════════════════════════════════════════════════ */
function initPageTransitions() {
  document.addEventListener('DOMContentLoaded', () => {
    document.body.classList.add('animate-in');
  });
}


/* ═══════════════════════════════════════════════════════════
   MAIN INIT
   ═══════════════════════════════════════════════════════════ */
document.addEventListener('DOMContentLoaded', () => {
  SLVSidebar.init();
  SLVDropdown.init();
  SLVSearch.init();
  SLVNotifications.init();
  SLVModal.init();
  SLVDrawer.init();
  SLVTabs.init();
  SLVCounters.init();
  initFlashMessages();
  initSettingsNav();

  // Init charts if Chart.js is loaded
  if (window.Chart) {
    SLVCharts.initAll();
  }

  // Init calendar if widget exists
  if (document.getElementById('miniCalendar')) {
    SLVCalendar.render('miniCalendar');
  }

  // Init tables
  document.querySelectorAll('[data-table]').forEach(t => {
    SLVTable.init(t.id);
  });

  // Update date badge
  const dateBadge = document.getElementById('currentDate');
  if (dateBadge) {
    const now = new Date();
    const opts = { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' };
    dateBadge.textContent = now.toLocaleDateString('en-IN', opts);
  }

  console.log('✅ SLV Dashboard initialized');
});

// Expose globally
window.SLV = { Sidebar: SLVSidebar, Modal: SLVModal, Drawer: SLVDrawer, Toast: SLVToast, Charts: SLVCharts };
