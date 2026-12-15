// Exercise the shipped browser scripts against minimal DOM fixtures without a network.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function script(file, document, extra = {}) {
    const context = vm.createContext({
        document, window: {addEventListener() {}}, setTimeout() {}, setInterval() {},
        ...extra
    });
    vm.runInContext(fs.readFileSync('static/' + file, 'utf8'), context);
    return context;
}

test('search stays active when switching category and claimed status', () => {
    let active, onInput;
    const links = ['All Items', 'Books', 'Claimed'].map(textContent => ({
        textContent,
        addEventListener(event, cb) { this.click = () => cb({preventDefault() {}}); },
        classList: {toggle(_, yes) { if (yes) active = links.find(x => x.textContent === textContent); }}
    }));
    active = links[0];
    const input = {value: 'Blue', addEventListener(_, cb) { onInput = cb; }};
    const cards = ['Blue book', 'Red book', 'Blue bag', 'Blue book'].map((textContent,i) => ({
        textContent, style: {}, dataset: {category: i === 2 ? 'other' : 'books', status: i === 3 ? 'claimed' : 'active'}
    }));
    script('dashboard.js', {
        addEventListener(_, cb) { cb(); },
        getElementById(id) { return id === 'search-input' ? input : {style: {},dataset: {}}; },
        querySelectorAll(sel) { return sel === '.card' ? cards : sel === '.filter-menu a' ? links : []; },
        querySelector() { return active; }
    });
    const visible = () => cards.map(c => c.style.display !== 'none');
    links[1].click();
    assert.deepEqual(visible(), [true,false,false,false]);
    input.value = 'red';
    onInput();
    assert.deepEqual(visible(), [false,true,false,false]);
    links[2].click();
    assert.deepEqual(visible(), [false,false,false,false]);
    input.value = '';
    onInput();
    assert.deepEqual(visible(), [false,false,false,true]);
});

test('late messages cannot replace a newer chat', async () => {
    const responses = [];
    const box = {innerHTML: ''};
    const context = script('messages.js', {
        addEventListener() {}, getElementById() { return box; }
    }, {apiFetch: () => new Promise(resolve => responses.push(resolve))});
    const first = vm.runInContext('activePostId=1;activeOtherUserId=2;fetchMessages()', context);
    const next = vm.runInContext('activeOtherUserId=3;fetchMessages()', context);
    responses[1]({json:async () => ({items: []})});
    await next;
    assert.match(box.innerHTML,/No messages yet/);
    box.innerHTML = 'new conversation';
    responses[0]({json:async () => ({items: []})});
    await first;
    assert.equal(box.innerHTML,'new conversation');
});

test('request helper attaches CSRF only for same-origin writes', async () => {
    const context = script('request.js', {querySelector: () => ({content:'test-token'})}, {
        Headers, URL, location: new URL('http://localhost/'),
        fetch: async (url, options) => options.headers
    });
    assert.equal((await context.apiFetch('/api/login',{method:'POST'})).get('X-CSRFToken'),'test-token');
    assert.equal((await context.apiFetch('/api/conversations')).has('X-CSRFToken'),false);
    assert.throws(() => context.apiFetch('https://example.invalid/',{method:'POST'}));
});
