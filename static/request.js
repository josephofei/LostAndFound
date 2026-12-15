function apiFetch(path, options = {}) {
    const url = new URL(path, location.href);
    if (url.origin !== location.origin) throw new Error('Expected same-origin API');
    const headers = new Headers(options.headers);
    if ((options.method || 'GET').toUpperCase() !== 'GET') {
        headers.set('X-CSRFToken', document.querySelector('meta[name="csrf-token"]').content);
    }
    return fetch(url, { ...options, headers, mode: 'same-origin' }).then(response => {
        if (response.status === 401 && !['/api/login', '/api/admin-login'].includes(url.pathname)) {
            location.assign('/');
        }
        return response;
    });
}
