document.addEventListener('DOMContentLoaded', function() {
    // Role Search Logic
    const roleSearch = document.getElementById('roleSearch');
    const roleSuggestions = document.getElementById('roleSuggestions');
    const suggestionButtons = roleSuggestions?.querySelectorAll('button');

    if (roleSearch) {
        roleSearch.addEventListener('input', function() {
            const val = this.value.toLowerCase();
            let hasMatch = false;
            suggestionButtons.forEach(btn => {
                if (btn.textContent.toLowerCase().includes(val)) {
                    btn.style.display = 'block';
                    hasMatch = true;
                } else {
                    btn.style.display = 'none';
                }
            });
            roleSuggestions.style.display = hasMatch ? 'block' : 'none';
        });

        suggestionButtons.forEach(btn => {
            btn.addEventListener('click', function() {
                roleSearch.value = this.textContent;
                roleSuggestions.style.display = 'none';
            });
        });

        document.addEventListener('click', function(e) {
            if (!roleSearch.contains(e.target) && !roleSuggestions.contains(e.target)) {
                roleSuggestions.style.display = 'none';
            }
        });
    }

    const uploadForm = document.getElementById('uploadForm');
    if (uploadForm) {
        uploadForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            const formData = new FormData(this);
            const submitBtn = this.querySelector('button[type="submit"]');
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Analyzing...';

            try {
                const response = await fetch('/analyze', {
                    method: 'POST',
                    body: formData
                });
                const result = await response.json();
                if (result.redirect) {
                    window.location.href = result.redirect;
                } else {
                    alert(result.error || 'Something went wrong');
                    submitBtn.disabled = false;
                    submitBtn.textContent = 'Analyze Resume';
                }
            } catch (error) {
                console.error('Error:', error);
                alert('An error occurred during analysis');
                submitBtn.disabled = false;
                submitBtn.textContent = 'Analyze Resume';
            }
        });
    }

    // Chart.js initialization if on dashboard
    // Circular Progress Logic
    function setProgress(percent, circleId) {
        const circle = document.getElementById(circleId);
        if (!circle) return;
        const radius = circle.r.baseVal.value;
        const circumference = radius * 2 * Math.PI;
        circle.style.strokeDasharray = `${circumference} ${circumference}`;
        const offset = circumference - (percent / 100 * circumference);
        circle.style.strokeDashoffset = offset;
    }

    const scoreMeter = document.getElementById('resumeScoreCircle');
    if (scoreMeter) {
        const score = scoreMeter.dataset.score;
        setTimeout(() => setProgress(score, 'resumeScoreCircle'), 500);
    }

    const atsMeter = document.getElementById('atsCompatibilityCircle');
    if (atsMeter) {
        const score = atsMeter.dataset.score;
        setTimeout(() => setProgress(score, 'atsCompatibilityCircle'), 700);
    }

    const skillChartCtx = document.getElementById('skillChart');
    if (skillChartCtx) {
        const foundCount = parseInt(skillChartCtx.dataset.found);
        const missingCount = parseInt(skillChartCtx.dataset.missing);
        
        new Chart(skillChartCtx, {
            type: 'bar',
            data: {
                labels: ['Found Skills', 'Missing Skills'],
                datasets: [{
                    label: 'Skills Overview',
                    data: [foundCount, missingCount],
                    backgroundColor: ['#10b981', '#ef4444'],
                    borderRadius: 8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: { beginAtZero: true, grid: { color: '#334155' }, ticks: { color: '#94a3b8' } },
                    x: { grid: { display: false }, ticks: { color: '#94a3b8' } }
                }
            }
        });
    }
});
