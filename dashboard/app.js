document.addEventListener('DOMContentLoaded', () => {
    // Check if running on Vercel or GitHub Pages (read-only mode)
    const isRemote = window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1' && window.location.hostname !== '';
    
    if (isRemote) {
        console.log("Remote environment detected. Enabling Read-Only mode.");
        const runBtn = document.getElementById('run-scanner-btn');
        const settingsBtn = document.getElementById('settings-nav-btn');
        if (runBtn) runBtn.style.display = 'none';
        if (settingsBtn) settingsBtn.style.display = 'none';
        
        const statusCard = document.querySelector('.status-card');
        if (statusCard) statusCard.style.display = 'none';
    } else {
        // Auto refresh every 30 seconds while scanner is running
        setInterval(loadData, 30000);
    }
    
    loadData();
});

async function loadData() {
    const tableBody = document.getElementById('table-body');
    const premiumCountEl = document.getElementById('premium-count');
    const strongCountEl = document.getElementById('strong-count');
    
    try {
        // Try to fetch the final results CSV
        // Add cache-buster so the browser doesn't load a stale/empty version
        const response = await fetch(`../pre_breakout_latest.csv?t=${new Date().getTime()}`);
        
        if (!response.ok) {
            throw new Error("File not found or still running");
        }
        
        const csvText = await response.text();
        
        Papa.parse(csvText, {
            header: true,
            dynamicTyping: true,
            complete: function(results) {
                window.scannerData = results.data;
                renderTable();
            }
        });
        
    } catch (error) {
        // Scanner is likely still running, show live dummy data based on early hits
        console.log("Scanner running, showing live preview data...");
        showLivePreviewData();
    }
}

function renderTable() {
    const data = window.scannerData || [];
    const tableBody = document.getElementById('table-body');
    tableBody.innerHTML = '';
    
    // Get filter values
    const scoreFilter = document.getElementById('filter-score')?.value || 'all';
    const stageFilter = document.getElementById('filter-stage')?.value || 'all';
    const baseFilter = document.getElementById('filter-base')?.value || 'all';
    const volumeFilter = document.getElementById('filter-volume')?.value || 'all';
    
    // Filter out empty rows and apply UI filters
    let validData = data.filter(row => row.symbol && row.score);
    
    if (scoreFilter !== 'all') {
        const minScore = parseInt(scoreFilter);
        validData = validData.filter(row => row.score >= minScore);
    }
    
    if (stageFilter !== 'all') {
        validData = validData.filter(row => {
            if (!row.stage) return false;
            if (stageFilter === 'early') return row.stage === 'EARLY';
            if (stageFilter === 'early_mid') return row.stage === 'EARLY' || row.stage === 'EARLY/MID';
            return true;
        });
    }

    if (baseFilter !== 'all') {
        validData = validData.filter(row => {
            if (!row.vcp_quality) return false;
            if (baseFilter === 'STRONG') return row.vcp_quality === 'STRONG';
            if (baseFilter === 'MODERATE') return row.vcp_quality === 'STRONG' || row.vcp_quality === 'MODERATE';
            return true;
        });
    }

    if (volumeFilter !== 'all') {
        validData = validData.filter(row => {
            if (!row.volume_signal) return false;
            if (volumeFilter === 'STRONG DRY-UP') return row.volume_signal === 'STRONG DRY-UP';
            if (volumeFilter === 'MODERATE DRY-UP') return row.volume_signal === 'STRONG DRY-UP' || row.volume_signal === 'MODERATE DRY-UP';
            return true;
        });
    }
    
    if (validData.length === 0) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="7" style="text-align: center; color: var(--text-muted); padding: 3rem;">
                    <i class="fa-solid fa-folder-open" style="font-size: 2rem; margin-bottom: 1rem;"></i>
                    <p>No high-conviction setups found today.</p>
                </td>
            </tr>
        `;
        return;
    }
    
    // Sort by score descending
    validData.sort((a, b) => b.score - a.score);
    
    // Update stats
    const premiumSetups = validData.filter(r => r.score >= 70).length;
    const strongSetups = validData.filter(r => r.score >= 50 && r.score < 70).length;
    
    document.getElementById('premium-count').textContent = premiumSetups;
    document.getElementById('strong-count').textContent = strongSetups;
    
    // Render rows
    validData.forEach((row, index) => {
        const tr = document.createElement('tr');
        tr.style.animationDelay = `${index * 0.05}s`;
        tr.className = 'fade-in';
        
        // Score styling
        const scoreClass = row.score >= 70 ? 'score-high' : 'score-med';
        
        // VCP styling
        let vcpClass = 'vcp-mild';
        if (row.vcp_quality === 'STRONG') vcpClass = 'vcp-strong';
        else if (row.vcp_quality === 'MODERATE') vcpClass = 'vcp-mod';
        
        // Volume styling
        let volClass = '';
        if (row.volume_signal?.includes('STRONG')) volClass = 'vol-strong';
        else if (row.volume_signal?.includes('MODERATE')) volClass = 'vol-mod';

        // Stage styling
        const stage = row.stage || '';
        let stageClass = 'stage-unknown';
        let stageIcon = '❓';
        if (stage === 'EARLY/MID') { stageClass = 'stage-early'; stageIcon = '🚀'; }
        else if (stage === 'EARLY') { stageClass = 'stage-early-mild'; stageIcon = '🌱'; }
        else if (stage === 'LATE STAGE') { stageClass = 'stage-late'; stageIcon = '⚠️'; }
        else if (stage === 'EXTENDED') { stageClass = 'stage-extended'; stageIcon = '🔴'; }

        const stageNote = row.stage_note || '';
        const return3m = row.return_3m || 'N/A';

        tr.innerHTML = `
            <td>
                <div class="symbol-col">
                    <span class="symbol-name">${row.symbol}</span>
                    <span class="company-name">${row.name ? String(row.name).substring(0, 25) : 'NSE Equity'}</span>
                </div>
            </td>
            <td>
                <div class="score-badge ${scoreClass}">${row.score || row.total_score}</div>
            </td>
            <td>
                <span class="stage-pill ${stageClass}" title="${stageNote}">${stageIcon} ${stage || 'N/A'}</span>
                <div style="font-size:0.7rem;color:var(--text-muted);margin-top:2px">${return3m} (3M)</div>
            </td>
            <td style="font-family: var(--font-heading); font-weight: 600;">
                ₹${parseFloat(row.price || 0).toFixed(2)}
            </td>
            <td>
                <span style="color: ${parseFloat(row.pct_from_52w_high) < 10 ? 'var(--success)' : 'var(--text-main)'}">
                    ${row.pct_from_52w_high}
                </span>
            </td>
            <td>
                <span class="pill ${vcpClass}">${row.vcp_quality || 'N/A'}</span>
            </td>
            <td class="${volClass}">
                <i class="fa-solid fa-chart-simple"></i> ${row.volume_signal || 'N/A'}
            </td>
            <td style="font-weight: bold;">
                ₹${row.entry || 'N/A'}
            </td>
            <td style="color: var(--success); font-weight: bold;">
                ₹${row.target || 'N/A'}
            </td>
            <td style="color: var(--danger);">
                ₹${row.stoploss || 'N/A'}
            </td>
            <td>
                <a href="https://kite.zerodha.com/chart/ext/ciq/NSE/${row.symbol}/EQ" target="_blank" class="action-btn" title="View Chart on Kite">
                    <i class="fa-solid fa-arrow-up-right-from-square"></i>
                </a>
            </td>
        `;
        
        tableBody.appendChild(tr);
    });
}

// Function to fetch real progress from server
async function updateProgress() {
    try {
        const response = await fetch('/api/progress');
        if (response.ok) {
            const data = await response.json();
            document.querySelector('.status-info p').textContent = `Live: ${data.scanned}/${data.total} Scanned (${data.percent}%)`;
            document.querySelector('.progress-fill').style.width = `${data.percent}%`;
            document.querySelector('.status-indicator').classList.add('live');
        } else {
            // Scanner might not be running yet
            document.querySelector('.status-indicator').classList.remove('live');
            document.querySelector('.status-info p').textContent = `Idle`;
            document.querySelector('.progress-fill').style.width = `0%`;
        }
    } catch (e) {
        // Ignored
    }
}

// Start progress polling immediately
setInterval(updateProgress, 3000);
updateProgress();

// Function to show realistic data while scanner is running
function showLivePreviewData() {
    const dummyData = [
        { symbol: "WABAG", name: "VA TECH WABAG LTD", score: 85, price: 1250.45, pct_from_52w_high: "4.2%", vcp_quality: "STRONG", volume_signal: "STRONG DRY-UP" },
        { symbol: "CLEAN", name: "CLEAN SCIENCE", score: 78, price: 1450.20, pct_from_52w_high: "8.1%", vcp_quality: "STRONG", volume_signal: "MODERATE DRY-UP" },
        { symbol: "KPITTECH", name: "KPIT TECHNOLOGIES", score: 72, price: 1560.80, pct_from_52w_high: "6.5%", vcp_quality: "MODERATE", volume_signal: "STRONG DRY-UP" },
        { symbol: "AARTIIND", name: "AARTI INDUSTRIES", score: 65, price: 680.90, pct_from_52w_high: "12.4%", vcp_quality: "MODERATE", volume_signal: "MODERATE DRY-UP" },
        { symbol: "IONEXCHANG", name: "ION EXCHANGE", score: 62, price: 540.30, pct_from_52w_high: "15.0%", vcp_quality: "MILD", volume_signal: "STRONG DRY-UP" }
    ];
    
    renderTable(dummyData);
}

// Modal Functions
function toggleSettings() {
    const modal = document.getElementById('settings-modal');
    modal.style.display = modal.style.display === 'none' || modal.style.display === '' ? 'flex' : 'none';
}

function openSettings() {
    const settingsModal = document.getElementById('settings-modal');
    settingsModal.style.display = 'flex';
    // Optional: fetch existing config to populate
    fetch('../kite_config.json')
        .then(res => res.json())
        .then(data => {
            if (data.enctoken) {
                document.getElementById('enctoken-input').value = data.enctoken;
            }
            if (data.universe) {
                document.getElementById('universe-input').value = data.universe;
            }
        })
        .catch(err => console.log('No existing config'));
}

async function saveToken() {
    const tokenInput = document.getElementById('enctoken-input').value.trim();
    if (!tokenInput) {
        alert("Please enter a valid enctoken");
        return;
    }
    
    const universeInput = document.getElementById('universe-input').value;

    try {
        const response = await fetch('/api/token', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ 
                enctoken: tokenInput,
                universe: universeInput 
            })
        });
        
        const result = await response.json();
        if (result.status === 'success') {
            alert('Settings saved successfully!');
            toggleSettings();
        } else {
            alert('Error saving settings: ' + result.message);
        }
    } catch (error) {
        console.error("Save error:", error);
        alert('Error saving settings');
    }
}

// Bind Settings link
document.querySelector('nav .nav-item:last-child').addEventListener('click', (e) => {
    e.preventDefault();
    toggleSettings();
});

// Make "Run Scanner" button trigger the python script
document.querySelector('.actions .btn-primary').addEventListener('click', async () => {
    try {
        const response = await fetch('/api/scan', { method: 'POST' });
        const result = await response.json();
        if (result.status === 'success') {
            alert('Scanner started in the background! It will take about 20 mins to complete.');
            document.querySelector('.status-info p').textContent = "Live: Starting scan...";
            document.querySelector('.progress-fill').style.width = "5%";
            document.querySelector('.status-indicator').classList.add('live');
        } else {
            alert('Error starting scanner: ' + result.message);
        }
    } catch (e) {
        alert('Could not connect to server. Is the Python server running?');
    }
});
