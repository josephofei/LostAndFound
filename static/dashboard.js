function toggleSidebar() {
    document.getElementById('sidePanel').classList.toggle('open');
    document.getElementById('sidebarOverlay').classList.toggle('active');
}

function closeSidebar() {
    document.getElementById('sidePanel').classList.remove('open');
    document.getElementById('sidebarOverlay').classList.remove('active');
}

document.addEventListener('DOMContentLoaded', () => {
    const searchInput = document.getElementById('search-input');
    const filterLinks = document.querySelectorAll('.filter-menu a');
    const noResults = document.getElementById('no-results');
    const noClaimed = document.getElementById('no-claimed');

    // FORMAT TIMESTAMPS
    function updateTimestamps() {
        document.querySelectorAll('.post-time').forEach(elem => {
            const timestamp = elem.getAttribute('data-timestamp');
            if (timestamp) {
                elem.textContent = 'posted ' + formatTimeAgo(timestamp);
            }
        });
    }

    updateTimestamps();
    setInterval(updateTimestamps, 60000);


    function applyFilters() {
        const query = searchInput.value.trim().toLowerCase();
        const category = document.querySelector('.filter-menu a.active').textContent.trim().toLowerCase();
        let count = 0;
        const cards = document.querySelectorAll('.card');
        cards.forEach(card => {
            const claimed = card.dataset.status === 'claimed';
            const included = category === 'all items' || (category === 'claimed'
                ? claimed : !claimed && card.dataset.category === category);
            const show = included && card.textContent.toLowerCase().includes(query);
            card.style.display = show ? '' : 'none';
            if (show) count++;
        });
        noClaimed.style.display = !count && category === 'claimed' && !query ? 'block' : 'none';
        noResults.style.display = !count && cards.length && noClaimed.style.display === 'none' ? 'block' : 'none';
    }

    searchInput.addEventListener('input', applyFilters);
    filterLinks.forEach(link => link.addEventListener('click', event => {
        event.preventDefault();
        filterLinks.forEach(item => item.classList.toggle('active', item === link));
        applyFilters();
    }));

    // LIVE POLLING — checks for new listings every 30 seconds
    const grid = document.getElementById('listings-grid');
    if (!grid) return;

    let latestId = parseInt(grid.dataset.latestId || '0', 10);

    function esc(str) {
        const d = document.createElement('div');
        d.textContent = str || '';
        return d.innerHTML.replace(/"/g, '&quot;');
    }

    function buildCard(post) {
        const imgHtml = post.image_url
            ? `<img src="/${esc(post.image_url)}" alt="${esc(post.item_name)}">`
            : `<div class="card-no-image"><span class="card-no-image-icon">📷</span><span class="card-no-image-label">No photo</span></div>`;

        const claimedOverlay = post.is_claimed ? '<div class="claimed-overlay">CLAIMED</div>' : '';
        const badge = post.category ? `<span class="card-badge">${esc(post.listing_type || 'unspecified')} · ${esc(post.category)}</span>` : '';

        const card = document.createElement('div');
        card.className = 'card card-highlight';
        card.dataset.id = post.id;
        card.dataset.category = (post.category || '').toLowerCase();
        card.dataset.status = post.is_claimed ? 'claimed' : 'active';
        card.addEventListener('click', () => { location.href = `/listing-info?id=${post.id}`; });
        card.innerHTML = `
            <div class="card-img-wrapper">
                <div class="card-img">${imgHtml}</div>
                ${claimedOverlay}
                ${badge}
            </div>
            <div class="card-body">
                <strong>${esc(post.item_name)}</strong>
                <p class="card-location"><span class="material-symbols-outlined">location_on</span> ${esc(post.location)}</p>
            </div>
        `;

        return card;
    }

    function showToast(count) {
        let toast = document.getElementById('new-listings-toast');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'new-listings-toast';
            toast.className = 'new-listings-toast';
            document.body.appendChild(toast);
        }
        toast.textContent = `${count} new listing${count !== 1 ? 's' : ''} added`;
        toast.classList.add('toast-visible');
        clearTimeout(toast._timer);
        toast._timer = setTimeout(() => toast.classList.remove('toast-visible'), 3500);
    }

    function pollNewListings() {
        apiFetch(`/api/listings/feed?since_id=${latestId}`)
            .then(r => r.json())
            .then(data => {
                const { new_posts, active_ids } = data;

                // Remove cards that no longer exist in the database
                const activeSet = new Set(active_ids);
                document.querySelectorAll('.card[data-id]').forEach(card => {
                    if (!activeSet.has(parseInt(card.dataset.id))) {
                        card.remove();
                    }
                });

                if (!new_posts.length) return applyFilters();

                // Remove empty state if it exists
                const emptyState = document.getElementById('empty-state');
                if (emptyState) emptyState.remove();

                // new_posts is newest-first; insert in reverse so newest ends up at top
                [...new_posts].reverse().forEach(post => {
                    if (post.id > latestId) latestId = post.id;
                    const card = buildCard(post);
                    const firstCard = grid.querySelector('.card');
                    if (firstCard) {
                        grid.insertBefore(card, firstCard);
                    } else {
                        grid.prepend(card);
                    }
                    setTimeout(() => card.classList.remove('card-highlight'), 1500);
                });

                applyFilters();
                showToast(new_posts.length);
            })
            .catch(() => console.warn('Listing refresh failed'));
    }

    setInterval(pollNewListings, 30000);
});

const scrollBtn = document.getElementById('scrollTopBtn');

window.addEventListener('scroll', () => {
    if (scrollBtn) {
        scrollBtn.style.display = document.documentElement.scrollTop > 20 ? 'block' : 'none';
    }
});

function scrollToTop() {
    window.scrollTo({ top: 0, behavior: 'smooth' });
}
