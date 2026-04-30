// --- Dashboard App Logic ---
document.addEventListener('DOMContentLoaded', () => {
    // Initial data fetch
    fetchPlayers();
    fetchLeaderboard();
    fetchRelations();
    fetchLogs();
    fetchGlobalStats();

    // Event Listeners
    document.getElementById('player-search').addEventListener('input', debounce(searchPlayers, 300));
    document.getElementById('refresh-leaderboard').addEventListener('click', fetchLeaderboard);
    document.getElementById('refresh-logs').addEventListener('click', fetchLogs);
    document.getElementById('find-path-btn').addEventListener('click', findPath);

    document.getElementById('find-path-btn').addEventListener('click', findPath);
});

// --- Player Manager ---
async function fetchPlayers() {
    try {
        const response = await fetch('/players/?limit=50');
        const players = await response.json();
        renderPlayers(players);
    } catch (error) {
        console.error('Error fetching players:', error);
    }
}

async function searchPlayers(e) {
    const query = e.target.value;
    if (!query) return fetchPlayers();
    
    try {
        const response = await fetch(`/players/search?q=${query}`);
        const players = await response.json();
        renderPlayers(players);
    } catch (error) {
        console.error('Error searching players:', error);
    }
}

function renderPlayers(players) {
    const list = document.getElementById('players-list');
    list.innerHTML = players.map(p => `
        <div class="player-item">
            <div class="player-info">
                <h3>${p.username}</h3>
                <p>${p.email}</p>
            </div>
            <div style="display: flex; gap: 0.5rem; align-items: center;">
                <span class="badge badge-level">LVL ${p.level}</span>
                <button class="btn-icon" onclick="deletePlayer('${p.id}')"><i data-lucide="trash-2" style="width: 16px;"></i></button>
            </div>
        </div>
    `).join('');
    
    try { lucide.createIcons(); } catch(e) {}
}

async function deletePlayer(id) {
    if (!confirm('Are you sure you want to delete this player?')) return;
    try {
        await fetch(`/players/${id}`, { method: 'DELETE' });
        fetchPlayers();
    } catch (error) {
        console.error('Error deleting player:', error);
    }
}

// --- Leaderboard ---
async function fetchLeaderboard() {
    try {
        const response = await fetch('/scores/leaderboard?limit=10');
        const data = await response.json();
        renderLeaderboard(data);
    } catch (error) {
        console.error('Error fetching leaderboard:', error);
    }
}

function renderLeaderboard(entries) {
    const body = document.getElementById('leaderboard-body');
    body.innerHTML = entries.map((e, index) => `
        <tr>
            <td><span class="rank-${index + 1}">#${index + 1}</span></td>
            <td><strong>${e.username || 'Player'}</strong></td>
            <td><strong>${e.total_score.toLocaleString()}</strong></td>
            <td>${e.games_played}</td>
        </tr>
    `).join('');
}

// --- Social Graph ---
async function fetchRelations() {
    try {
        const response = await fetch('/relations/?limit=20');
        const relations = await response.json();
        document.getElementById('friendship-count').innerText = `${relations.length} relations`;
        renderRelations(relations);
    } catch (error) {
        console.error('Error fetching relations:', error);
    }
}

function renderRelations(relations) {
    const list = document.getElementById('social-list');
    list.innerHTML = relations.map(r => `
        <div class="social-link">
            <i data-lucide="user" style="width: 16px;"></i>
            <span>${r.player_a}</span>
            <i data-lucide="arrow-right-left" class="arrow" style="width: 14px;"></i>
            <span>${r.player_b}</span>
        </div>
    `).join('');
    try { lucide.createIcons(); } catch(e) {}
}

async function findPath() {
    const start = document.getElementById('path-start').value;
    const end = document.getElementById('path-end').value;
    const resultContainer = document.getElementById('path-result-container');

    if (!start || !end) return alert('Please enter both usernames');

    try {
        resultContainer.classList.remove('path-result-hidden');
        resultContainer.innerHTML = '<div class="loading">Searching path...</div>';

        const response = await fetch(`/relations/path?player_a=${encodeURIComponent(start)}&player_b=${encodeURIComponent(end)}`);
        const data = await response.json();

        if (response.status !== 200) {
            resultContainer.innerHTML = `<div style="color: var(--danger)">Error: ${data.detail}</div>`;
            return;
        }

        if (!data.connected) {
            resultContainer.innerHTML = `<div style="color: var(--text-secondary)">No connection found between <strong>${start}</strong> and <strong>${end}</strong>.</div>`;
            return;
        }

        resultContainer.innerHTML = `
            <div class="path-degree">${data.degrees} degrees of separation</div>
            <div class="path-viz">
                ${data.path.map((node, i) => `
                    <div class="path-node" style="animation-delay: ${i * 0.1}s">${node}</div>
                    ${i < data.path.length - 1 ? '<div class="path-connector"></div>' : ''}
                `).join('')}
            </div>
        `;
    } catch (error) {
        console.error('Error finding path:', error);
        resultContainer.innerHTML = '<div style="color: var(--danger)">Connection error.</div>';
    }
}

// --- Logs & Analytics ---
async function fetchLogs() {
    try {
        const response = await fetch('/logs/events?limit=30');
        const events = await response.json();
        renderLogs(events);
    } catch (error) {
        console.error('Error fetching logs:', error);
    }
}

function renderLogs(events) {
    const panel = document.getElementById('logs-panel');
    panel.innerHTML = events.map(e => `
        <div class="log-entry">
            <span class="log-time">${new Date(e.timestamp).toLocaleTimeString()}</span>
            <span class="log-type">[${e.event_type.toUpperCase()}]</span>
            <span><strong>${e.username || 'Player'}</strong>: ${JSON.stringify(e.data)}</span>
        </div>
    `).join('');
}

async function fetchGlobalStats() {
    try {
        const response = await fetch('/logs/analytics/global');
        const stats = await response.json();
        const footer = document.getElementById('global-stats');
        
        // Try to get username for most active player
        let mostActiveName = stats.most_active_player ? stats.most_active_player.substring(0, 8) : 'None';
        try {
            const pResp = await fetch(`/players/${stats.most_active_player}`);
            if (pResp.ok) {
                const pData = await pResp.json();
                mostActiveName = pData.username;
            }
        } catch (e) {}

        footer.innerHTML = `
            <strong>Total Events:</strong> ${stats.total_events} | 
            <strong>Unique Players:</strong> ${stats.unique_players} | 
            <strong>Most Active:</strong> ${mostActiveName}
        `;
    } catch (error) {
        console.error('Error fetching stats:', error);
    }
}

// --- Utils ---
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}
