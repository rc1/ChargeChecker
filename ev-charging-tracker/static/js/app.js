/**
 * EV Charging Tracker - Frontend JavaScript
 */

// State
let currentData = null;
let currentLocation = 'all';
let availabilityChart = null;
let hourlyChart = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initModal();
    initTimeRangeSelect();
    refreshData();
    updateSchedulerStatus();
    
    // Auto-refresh every 5 minutes
    setInterval(refreshData, 5 * 60 * 1000);
    setInterval(updateSchedulerStatus, 60 * 1000);
});

// Tab handling
function initTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            currentLocation = tab.dataset.location;
            renderChargers();
        });
    });
}

// Modal handling
function initModal() {
    const modal = document.getElementById('charger-modal');
    const closeBtn = modal.querySelector('.close-modal');
    
    closeBtn.addEventListener('click', () => {
        modal.classList.remove('active');
    });
    
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.remove('active');
        }
    });
}

// Time range select
function initTimeRangeSelect() {
    document.getElementById('time-range').addEventListener('change', (e) => {
        loadStats(parseInt(e.target.value));
    });
}

// Fetch and refresh data
async function refreshData() {
    try {
        const response = await fetch('/api/status');
        const data = await response.json();
        
        if (data.success) {
            currentData = data;
            updateSummary(data.summary);
            renderChargers();
            updateLastUpdate(data.timestamp);
        } else {
            console.error('Error fetching data:', data.error);
        }
    } catch (error) {
        console.error('Error fetching data:', error);
    }
    
    // Also load stats
    const days = parseInt(document.getElementById('time-range').value);
    loadStats(days);
}

// Update summary cards
function updateSummary(summary) {
    document.getElementById('total-chargers').textContent = summary.total_chargers;
    document.getElementById('available-chargers').textContent = summary.available;
    document.getElementById('in-use-chargers').textContent = summary.in_use;
    document.getElementById('offline-chargers').textContent = summary.offline + summary.unknown;
}

// Update last update time
function updateLastUpdate(timestamp) {
    const date = new Date(timestamp);
    document.getElementById('last-update').textContent = `Updated: ${date.toLocaleTimeString()}`;
}

// Render chargers list
function renderChargers() {
    const container = document.getElementById('chargers-list');
    
    if (!currentData || !currentData.locations) {
        container.innerHTML = '<div class="loading">Loading chargers...</div>';
        return;
    }
    
    let chargers = [];
    
    if (currentLocation === 'all') {
        // Combine all locations, avoiding duplicates
        const seen = new Set();
        for (const loc of Object.values(currentData.locations)) {
            for (const charger of loc.chargers) {
                if (!seen.has(charger.id)) {
                    chargers.push(charger);
                    seen.add(charger.id);
                }
            }
        }
    } else if (currentData.locations[currentLocation]) {
        chargers = currentData.locations[currentLocation].chargers;
    }
    
    if (chargers.length === 0) {
        container.innerHTML = '<div class="loading">No chargers found</div>';
        return;
    }
    
    // Sort by distance
    chargers.sort((a, b) => a.distance_km - b.distance_km);
    
    container.innerHTML = chargers.map(charger => renderChargerCard(charger)).join('');
    
    // Add click handlers
    container.querySelectorAll('.charger-card').forEach(card => {
        card.addEventListener('click', () => {
            showChargerDetail(card.dataset.id);
        });
    });
}

// Render a single charger card
function renderChargerCard(charger) {
    const statusClass = getStatusClass(charger.overall_status);
    const statusLabel = getStatusLabel(charger.overall_status);
    
    const connectorsHtml = charger.connectors.map((conn, idx) => {
        const connStatus = charger.connector_statuses[idx] || {};
        const connStatusClass = getStatusClass(connStatus.status || 'UNKNOWN');
        return `
            <div class="connector">
                <span class="connector-status ${connStatusClass}"></span>
                <span class="connector-info">${conn.plug_type || conn.type} ${conn.max_rate_kw}kW</span>
            </div>
        `;
    }).join('');
    
    const tariffHtml = charger.tariff && charger.tariff.amount 
        ? `<div class="tariff">£${charger.tariff.amount}/kWh</div>` 
        : '';
    
    return `
        <div class="charger-card" data-id="${charger.id}">
            <div class="charger-header">
                <span class="charger-name">${escapeHtml(charger.site_name)}</span>
                <span class="status-badge ${statusClass}">${statusLabel}</span>
            </div>
            <div class="charger-address">${escapeHtml(charger.address)}</div>
            <div class="charger-distance">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z"/>
                </svg>
                ${charger.distance_km} km away
            </div>
            <div class="connectors-list">
                ${connectorsHtml}
            </div>
            ${tariffHtml}
        </div>
    `;
}

// Show charger detail modal
async function showChargerDetail(chargerId) {
    const modal = document.getElementById('charger-modal');
    const detailContainer = document.getElementById('charger-detail');
    
    modal.classList.add('active');
    detailContainer.innerHTML = '<div class="loading">Loading charger details...</div>';
    
    try {
        const response = await fetch(`/api/charger/${chargerId}?days=7`);
        const data = await response.json();
        
        if (data.success) {
            detailContainer.innerHTML = renderChargerDetail(data);
        } else {
            detailContainer.innerHTML = `<div class="loading">Error: ${data.error}</div>`;
        }
    } catch (error) {
        detailContainer.innerHTML = `<div class="loading">Error loading details</div>`;
    }
}

// Render charger detail content
function renderChargerDetail(data) {
    const charger = data.charger;
    const currentStatus = data.current_status;
    const history = data.history || [];
    const hourlyPattern = data.hourly_pattern || [];
    
    // Calculate stats from history
    const totalChecks = history.length;
    const availableChecks = history.filter(h => h.overall_status === 'AVAILABLE').length;
    const availabilityRate = totalChecks > 0 ? Math.round(availableChecks / totalChecks * 100) : 0;
    
    const historyHtml = history.slice(0, 20).map(h => {
        const time = new Date(h.timestamp);
        const statusClass = getStatusClass(h.overall_status);
        return `
            <div class="history-item">
                <span class="history-time">${time.toLocaleString()}</span>
                <span class="history-status ${statusClass}">${getStatusLabel(h.overall_status)}</span>
            </div>
        `;
    }).join('');
    
    return `
        <div class="charger-detail-header">
            <h3>${escapeHtml(charger.site_name)}</h3>
            <p>${escapeHtml(charger.street)}, ${escapeHtml(charger.city)} ${escapeHtml(charger.postcode)}</p>
        </div>
        
        <div class="charger-detail-stats">
            <div class="detail-stat">
                <div class="detail-stat-value">${currentStatus ? getStatusLabel(currentStatus.overall_status) : 'N/A'}</div>
                <div class="detail-stat-label">Current Status</div>
            </div>
            <div class="detail-stat">
                <div class="detail-stat-value">${availabilityRate}%</div>
                <div class="detail-stat-label">Availability (7 days)</div>
            </div>
            <div class="detail-stat">
                <div class="detail-stat-value">${totalChecks}</div>
                <div class="detail-stat-label">Status Checks</div>
            </div>
            <div class="detail-stat">
                <div class="detail-stat-value">${charger.connectors ? charger.connectors.length : 0}</div>
                <div class="detail-stat-label">Connectors</div>
            </div>
        </div>
        
        <h4 style="margin: 1rem 0 0.5rem;">Recent History</h4>
        <div class="history-list">
            ${historyHtml || '<p>No history available yet</p>'}
        </div>
    `;
}

// Load statistics
async function loadStats(days) {
    try {
        const response = await fetch(`/api/stats?days=${days}`);
        const data = await response.json();
        
        if (data.success) {
            renderAvailabilityChart(data.hourly_pattern);
            renderHourlyChart(data.hourly_pattern);
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Render availability chart
function renderAvailabilityChart(hourlyData) {
    const ctx = document.getElementById('availability-chart').getContext('2d');
    
    if (availabilityChart) {
        availabilityChart.destroy();
    }
    
    if (!hourlyData || hourlyData.length === 0) {
        return;
    }
    
    const labels = hourlyData.map(h => `${h.hour}:00`);
    const availableData = hourlyData.map(h => h.status_breakdown?.AVAILABLE || 0);
    const inUseData = hourlyData.map(h => 
        (h.status_breakdown?.IN_USE || 0) + 
        (h.status_breakdown?.CHARGING || 0) +
        (h.status_breakdown?.OCCUPIED || 0)
    );
    const otherData = hourlyData.map(h => 
        h.total_checks - (availableData[hourlyData.indexOf(h)] + inUseData[hourlyData.indexOf(h)])
    );
    
    availabilityChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Available',
                    data: availableData,
                    backgroundColor: '#22c55e',
                    stack: 'stack0',
                },
                {
                    label: 'In Use',
                    data: inUseData,
                    backgroundColor: '#ef4444',
                    stack: 'stack0',
                },
                {
                    label: 'Offline/Unknown',
                    data: otherData,
                    backgroundColor: '#9ca3af',
                    stack: 'stack0',
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                },
                title: {
                    display: true,
                    text: 'Charger Status by Hour'
                }
            },
            scales: {
                x: {
                    stacked: true
                },
                y: {
                    stacked: true,
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Status Checks'
                    }
                }
            }
        }
    });
}

// Render hourly availability pattern chart
function renderHourlyChart(hourlyData) {
    const ctx = document.getElementById('hourly-chart').getContext('2d');
    
    if (hourlyChart) {
        hourlyChart.destroy();
    }
    
    if (!hourlyData || hourlyData.length === 0) {
        return;
    }
    
    const labels = hourlyData.map(h => `${h.hour}:00`);
    const availabilityRates = hourlyData.map(h => h.availability_rate);
    
    hourlyChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Availability Rate',
                data: availabilityRates,
                borderColor: '#2563eb',
                backgroundColor: 'rgba(37, 99, 235, 0.1)',
                fill: true,
                tension: 0.3
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                },
                title: {
                    display: true,
                    text: 'Average Availability Rate by Hour of Day'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: 100,
                    title: {
                        display: true,
                        text: 'Availability %'
                    }
                }
            }
        }
    });
}

// Update scheduler status
async function updateSchedulerStatus() {
    try {
        const response = await fetch('/api/scheduler');
        const data = await response.json();
        
        document.getElementById('scheduler-status').textContent = 
            data.is_running ? 'Running' : 'Stopped';
        document.getElementById('scheduler-status').style.color = 
            data.is_running ? '#22c55e' : '#ef4444';
        
        if (data.last_check_time) {
            const lastCheck = new Date(data.last_check_time);
            document.getElementById('last-check').textContent = lastCheck.toLocaleString();
        }
        
        if (data.next_run_time) {
            const nextRun = new Date(data.next_run_time);
            document.getElementById('next-check').textContent = nextRun.toLocaleString();
        }
    } catch (error) {
        console.error('Error updating scheduler status:', error);
    }
}

// Utility functions
function getStatusClass(status) {
    const statusMap = {
        'AVAILABLE': 'available',
        'IN_USE': 'in-use',
        'CHARGING': 'in-use',
        'OCCUPIED': 'in-use',
        'OFFLINE': 'offline',
        'OUT_OF_SERVICE': 'offline',
        'UNAVAILABLE': 'offline',
        'PARTIAL': 'partial',
        'MIXED': 'partial',
        'UNKNOWN': 'unknown'
    };
    return statusMap[status] || 'unknown';
}

function getStatusLabel(status) {
    const labelMap = {
        'AVAILABLE': 'Available',
        'IN_USE': 'In Use',
        'CHARGING': 'Charging',
        'OCCUPIED': 'Occupied',
        'OFFLINE': 'Offline',
        'OUT_OF_SERVICE': 'Out of Service',
        'UNAVAILABLE': 'Unavailable',
        'PARTIAL': 'Partial',
        'MIXED': 'Mixed',
        'UNKNOWN': 'Unknown'
    };
    return labelMap[status] || status;
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
