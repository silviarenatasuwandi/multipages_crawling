/**
 * PPW-PageRank Main JavaScript
 * Logika antarmuka, toggle sidebar, dan validasi form
 */

document.addEventListener('DOMContentLoaded', function () {
    // ----------------------------------------------------------------------
    // 1. Sidebar Toggle & Responsive Handling
    // ----------------------------------------------------------------------
    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebarOverlay = document.getElementById('sidebarOverlay');

    if (sidebarToggle && sidebar) {
        sidebarToggle.addEventListener('click', function () {
            if (window.innerWidth >= 992) {
                // Desktop: collapse sidebar
                sidebar.classList.toggle('collapsed');
                localStorage.setItem('sidebar_collapsed', sidebar.classList.contains('collapsed'));
            } else {
                // Mobile: slide in/out
                sidebar.classList.toggle('active-mobile');
                if (sidebarOverlay) {
                    sidebarOverlay.classList.toggle('active');
                }
            }
        });
    }

    if (sidebarOverlay) {
        sidebarOverlay.addEventListener('click', function () {
            sidebar.classList.remove('active-mobile');
            sidebarOverlay.classList.remove('active');
        });
    }

    // Restore desktop sidebar collapse state
    if (window.innerWidth >= 992 && localStorage.getItem('sidebar_collapsed') === 'true') {
        sidebar.classList.add('collapsed');
    }

    // ----------------------------------------------------------------------
    // 2. Auto-dismiss alerts after 5 seconds
    // ----------------------------------------------------------------------
    const flashAlerts = document.querySelectorAll('.alert-dismissible');
    flashAlerts.forEach(function (alert) {
        setTimeout(function () {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            if (bsAlert) {
                bsAlert.close();
            }
        }, 6000);
    });

    // ----------------------------------------------------------------------
    // 3. Web Crawling Form Validation
    // ----------------------------------------------------------------------
    const crawlForm = document.getElementById('crawlConfigForm');
    if (crawlForm) {
        const startUrlInput = document.getElementById('start_url');
        const maxPagesInput = document.getElementById('max_pages');
        const resetBtn = document.getElementById('resetFormBtn');

        // Form Submit Validation
        crawlForm.addEventListener('submit', function (e) {
            let isValid = true;

            // Validasi URL
            if (!startUrlInput.value.trim()) {
                startUrlInput.classList.add('is-invalid');
                isValid = false;
            } else {
                try {
                    const parsedUrl = new URL(startUrlInput.value.trim());
                    if (parsedUrl.protocol !== 'http:' && parsedUrl.protocol !== 'https:') {
                        startUrlInput.classList.add('is-invalid');
                        isValid = false;
                    } else {
                        startUrlInput.classList.remove('is-invalid');
                    }
                } catch (_) {
                    startUrlInput.classList.add('is-invalid');
                    isValid = false;
                }
            }

            // Validasi Max Pages (1 - 300)
            const maxVal = parseInt(maxPagesInput.value, 10);
            if (isNaN(maxVal) || maxVal < 1 || maxVal > 300) {
                maxPagesInput.classList.add('is-invalid');
                isValid = false;
            } else {
                maxPagesInput.classList.remove('is-invalid');
            }

            if (!isValid) {
                e.preventDefault();
                e.stopPropagation();
            }
        });

        // Reset button
        if (resetBtn) {
            resetBtn.addEventListener('click', function () {
                startUrlInput.value = 'https://trunojoyo.ac.id/';
                maxPagesInput.value = '300';
                startUrlInput.classList.remove('is-invalid');
                maxPagesInput.classList.remove('is-invalid');
            });
        }
    }

    // ----------------------------------------------------------------------
    // 4. PageRank Form Validation
    // ----------------------------------------------------------------------
    const pagerankForm = document.getElementById('pagerankConfigForm');
    if (pagerankForm) {
        pagerankForm.addEventListener('submit', function (e) {
            const damping = parseFloat(document.getElementById('damping_factor')?.value);
            const iterations = parseInt(document.getElementById('max_iterations')?.value, 10);

            if (isNaN(damping) || damping <= 0 || damping >= 1) {
                alert('Damping factor harus berupa angka antara 0 dan 1 (contoh: 0.85).');
                e.preventDefault();
                return;
            }

            if (isNaN(iterations) || iterations < 1) {
                alert('Maksimal iterasi harus bernilai minimal 1.');
                e.preventDefault();
                return;
            }
        });
    }
});

