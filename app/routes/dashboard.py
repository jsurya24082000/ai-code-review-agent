"""Dashboard route - serves the frontend."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def dashboard():
    """Serve the dashboard UI."""
    return DASHBOARD_HTML


DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Code Review Agent</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://unpkg.com/lucide@latest"></script>
    <style>
        body { font-family: 'Inter', system-ui, sans-serif; }
        .gradient-bg { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
        .card { transition: all 0.2s; }
        .card:hover { transform: translateY(-2px); box-shadow: 0 10px 40px rgba(0,0,0,0.1); }
        .severity-critical { color: #dc2626; background: #fef2f2; }
        .severity-high { color: #ea580c; background: #fff7ed; }
        .severity-medium { color: #ca8a04; background: #fefce8; }
        .severity-low { color: #2563eb; background: #eff6ff; }
        .severity-info { color: #6b7280; background: #f9fafb; }
        .pulse { animation: pulse 2s infinite; }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .5; } }
    </style>
</head>
<body class="bg-gray-50 min-h-screen">
    <!-- Header -->
    <header class="gradient-bg text-white shadow-lg">
        <div class="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
            <div class="flex items-center gap-3">
                <i data-lucide="bot" class="w-8 h-8"></i>
                <h1 class="text-2xl font-bold">AI Code Review Agent</h1>
            </div>
            <div class="flex items-center gap-4">
                <span id="status-badge" class="px-3 py-1 rounded-full text-sm bg-green-400/20 text-green-100">
                    ● Connected
                </span>
            </div>
        </div>
    </header>

    <main class="max-w-7xl mx-auto px-6 py-8">
        <!-- Connect Repository Section -->
        <section class="mb-8">
            <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
                <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
                    <i data-lucide="git-branch" class="w-5 h-5 text-purple-600"></i>
                    Connect Repository
                </h2>
                <div class="flex gap-3">
                    <input id="repo-input" type="text" placeholder="owner/repo or https://github.com/owner/repo"
                           class="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-transparent outline-none">
                    <button onclick="connectRepo()" class="px-6 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition font-medium">
                        Connect
                    </button>
                </div>
                <p id="connect-status" class="mt-2 text-sm text-gray-500"></p>
            </div>
        </section>

        <!-- Stats Grid -->
        <section class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5 card">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-gray-500">Repositories</p>
                        <p id="stat-repos" class="text-2xl font-bold text-gray-800">0</p>
                    </div>
                    <i data-lucide="folder-git-2" class="w-8 h-8 text-purple-400"></i>
                </div>
            </div>
            <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5 card">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-gray-500">Reviews</p>
                        <p id="stat-reviews" class="text-2xl font-bold text-gray-800">0</p>
                    </div>
                    <i data-lucide="scan-search" class="w-8 h-8 text-blue-400"></i>
                </div>
            </div>
            <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5 card">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-gray-500">Issues Found</p>
                        <p id="stat-findings" class="text-2xl font-bold text-gray-800">0</p>
                    </div>
                    <i data-lucide="bug" class="w-8 h-8 text-red-400"></i>
                </div>
            </div>
            <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5 card">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-gray-500">Files Analyzed</p>
                        <p id="stat-files" class="text-2xl font-bold text-gray-800">0</p>
                    </div>
                    <i data-lucide="file-code" class="w-8 h-8 text-green-400"></i>
                </div>
            </div>
        </section>

        <!-- Two Column Layout -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Repositories -->
            <section class="lg:col-span-1">
                <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
                    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
                        <i data-lucide="database" class="w-5 h-5 text-gray-600"></i>
                        Repositories
                    </h2>
                    <div id="repo-list" class="space-y-3">
                        <p class="text-sm text-gray-400 italic">No repositories connected</p>
                    </div>
                </div>
            </section>

            <!-- Recent Reviews -->
            <section class="lg:col-span-2">
                <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
                    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
                        <i data-lucide="clipboard-check" class="w-5 h-5 text-gray-600"></i>
                        Recent Reviews
                    </h2>
                    <div id="review-list" class="space-y-3">
                        <p class="text-sm text-gray-400 italic">No reviews yet</p>
                    </div>
                </div>
            </section>
        </div>

        <!-- Review Detail Modal -->
        <div id="review-modal" class="hidden fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
            <div class="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[80vh] overflow-y-auto p-6">
                <div class="flex justify-between items-center mb-4">
                    <h3 id="modal-title" class="text-xl font-bold text-gray-800">Review Details</h3>
                    <button onclick="closeModal()" class="p-2 hover:bg-gray-100 rounded-lg">
                        <i data-lucide="x" class="w-5 h-5"></i>
                    </button>
                </div>
                <div id="modal-content"></div>
            </div>
        </div>
    </main>

    <script>
        const API = '';

        // Initialize
        document.addEventListener('DOMContentLoaded', () => {
            lucide.createIcons();
            loadRepos();
            loadReviews();
        });

        async function connectRepo() {
            const input = document.getElementById('repo-input');
            const status = document.getElementById('connect-status');
            const url = input.value.trim();
            if (!url) return;

            status.textContent = '⏳ Connecting...';
            status.className = 'mt-2 text-sm text-blue-600';

            try {
                const res = await fetch(`${API}/api/repos/connect`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ repo_url: url })
                });
                if (res.ok) {
                    status.textContent = '✅ Connected successfully!';
                    status.className = 'mt-2 text-sm text-green-600';
                    input.value = '';
                    loadRepos();
                } else {
                    const err = await res.json();
                    status.textContent = `❌ ${err.detail || 'Failed to connect'}`;
                    status.className = 'mt-2 text-sm text-red-600';
                }
            } catch (e) {
                status.textContent = `❌ Error: ${e.message}`;
                status.className = 'mt-2 text-sm text-red-600';
            }
        }

        async function loadRepos() {
            try {
                const res = await fetch(`${API}/api/repos/`);
                const repos = await res.json();
                document.getElementById('stat-repos').textContent = repos.length;

                const list = document.getElementById('repo-list');
                if (repos.length === 0) {
                    list.innerHTML = '<p class="text-sm text-gray-400 italic">No repositories connected</p>';
                    return;
                }
                list.innerHTML = repos.map(r => `
                    <div class="p-3 border border-gray-100 rounded-lg hover:bg-gray-50 cursor-pointer" onclick="triggerReview('${r.id}')">
                        <div class="flex items-center justify-between">
                            <div>
                                <p class="font-medium text-gray-800">${r.full_name}</p>
                                <p class="text-xs text-gray-500">${r.language || 'Unknown'} • ${r.file_count} files</p>
                            </div>
                            <button class="px-3 py-1 text-xs bg-purple-100 text-purple-700 rounded-md hover:bg-purple-200">
                                Review
                            </button>
                        </div>
                    </div>
                `).join('');
            } catch (e) {
                console.error('Failed to load repos:', e);
            }
        }

        async function loadReviews() {
            try {
                const res = await fetch(`${API}/api/reviews/`);
                const reviews = await res.json();
                document.getElementById('stat-reviews').textContent = reviews.length;

                let totalFindings = 0, totalFiles = 0;
                reviews.forEach(r => { totalFindings += r.findings_count; totalFiles += r.files_reviewed; });
                document.getElementById('stat-findings').textContent = totalFindings;
                document.getElementById('stat-files').textContent = totalFiles;

                const list = document.getElementById('review-list');
                if (reviews.length === 0) {
                    list.innerHTML = '<p class="text-sm text-gray-400 italic">No reviews yet. Connect a repo and click Review.</p>';
                    return;
                }
                list.innerHTML = reviews.slice(0, 10).map(r => {
                    const statusIcon = r.status === 'completed' ? '✅' : r.status === 'in_progress' ? '⏳' : r.status === 'failed' ? '❌' : '⏸️';
                    return `
                    <div class="p-4 border border-gray-100 rounded-lg hover:bg-gray-50 cursor-pointer" onclick="viewReview('${r.id}')">
                        <div class="flex items-center justify-between">
                            <div>
                                <p class="font-medium text-gray-800">${statusIcon} Review ${r.id.slice(0,8)}...</p>
                                <p class="text-xs text-gray-500">${r.branch || 'main'} • ${r.files_reviewed} files • ${r.findings_count} findings</p>
                            </div>
                            <span class="text-xs text-gray-400">${new Date(r.created_at).toLocaleDateString()}</span>
                        </div>
                        ${r.summary ? `<p class="mt-2 text-sm text-gray-600 line-clamp-2">${r.summary.slice(0, 150)}...</p>` : ''}
                    </div>
                    `;
                }).join('');
            } catch (e) {
                console.error('Failed to load reviews:', e);
            }
        }

        async function triggerReview(repoId) {
            if (!confirm('Start a new code review for this repository?')) return;
            try {
                const res = await fetch(`${API}/api/reviews/`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ repo_id: repoId })
                });
                if (res.ok) {
                    alert('Review queued! Refresh in a minute to see results.');
                    loadReviews();
                }
            } catch (e) {
                alert('Failed to trigger review: ' + e.message);
            }
        }

        async function viewReview(reviewId) {
            try {
                const res = await fetch(`${API}/api/reviews/${reviewId}`);
                const review = await res.json();

                document.getElementById('modal-title').textContent = `Review ${reviewId.slice(0,8)}`;
                const content = document.getElementById('modal-content');

                let html = `<div class="mb-4 p-4 bg-gray-50 rounded-lg">
                    <p><strong>Status:</strong> ${review.status}</p>
                    <p><strong>Files Reviewed:</strong> ${review.files_reviewed}</p>
                    <p><strong>Findings:</strong> ${review.findings_count}</p>
                </div>`;

                if (review.summary) {
                    html += `<div class="mb-4 p-4 bg-blue-50 rounded-lg">
                        <h4 class="font-semibold mb-2">Summary</h4>
                        <p class="text-sm whitespace-pre-wrap">${review.summary}</p>
                    </div>`;
                }

                if (review.findings && review.findings.length > 0) {
                    html += '<h4 class="font-semibold mb-3">Findings</h4>';
                    html += review.findings.map(f => `
                        <div class="mb-3 p-4 rounded-lg border severity-${f.severity}">
                            <div class="flex items-center gap-2 mb-1">
                                <span class="px-2 py-0.5 rounded text-xs font-medium uppercase">${f.severity}</span>
                                <span class="px-2 py-0.5 rounded text-xs bg-gray-200">${f.category}</span>
                            </div>
                            <p class="font-medium">${f.title}</p>
                            <p class="text-sm text-gray-600 mt-1">${f.file_path}:${f.line_start || '?'}</p>
                            <p class="text-sm mt-2">${f.description}</p>
                            ${f.suggestion ? `<p class="text-sm mt-2 text-green-700">💡 ${f.suggestion}</p>` : ''}
                            ${f.fixed_code ? `<pre class="mt-2 p-2 bg-gray-800 text-green-300 rounded text-xs overflow-x-auto">${f.fixed_code}</pre>` : ''}
                        </div>
                    `).join('');
                }

                content.innerHTML = html;
                document.getElementById('review-modal').classList.remove('hidden');
            } catch (e) {
                alert('Failed to load review: ' + e.message);
            }
        }

        function closeModal() {
            document.getElementById('review-modal').classList.add('hidden');
        }

        // Close modal on escape key
        document.addEventListener('keydown', e => {
            if (e.key === 'Escape') closeModal();
        });
    </script>
</body>
</html>
"""
