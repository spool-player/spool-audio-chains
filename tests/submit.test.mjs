// SPDX-License-Identifier: MPL-2.0
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { deflateSync } from 'node:zlib';

import { chainFromFragment, main, maximumUrl, proposal } from '../submit/submit.js';

const text = readFileSync(new URL('../chains/living-room-speaker-eq.json', import.meta.url), 'utf8');
// Spool sends the canonical file as a zlib stream in base64url (AudioChainFile::submitUrl).
const fragment = '#c=' + deflateSync(Buffer.from(text), { level: 9 }).toString('base64url');
const expected = 'https://github.com/spool-player/spool-audio-chains/new/main'
    + '?filename=chains%2Fliving-room-speaker-eq.json'
    + '&value=' + encodeURIComponent(text)
    + '&message=' + encodeURIComponent('Add chain: Living-room speaker EQ');

function fakeWindow(location) {
    const elements = new Map();
    const element = () => ({
        hidden: true, textContent: '', href: '', classList: { toggle() {} }, toggleAttribute() {},
        listeners: {}, addEventListener(type, listener) { this.listeners[type] = listener; }
    });
    const document = {
        getElementById(id) {
            if (!elements.has(id))
                elements.set(id, element());
            return elements.get(id);
        }
    };
    return { window: { document, location, navigator: {} }, elements };
}

test('decodes exactly the file Spool sent', async () => {
    const { text: decoded, chain } = await chainFromFragment(fragment);
    assert.equal(decoded, text);
    assert.equal(chain.slug, 'living-room-speaker-eq');
});

test('builds the exact GitHub new-file link', () => {
    assert.deepEqual(proposal(JSON.parse(text), text), { url: expected, paste: false });
});

test('reads only the fragment and makes no requests', async () => {
    const original = globalThis.fetch;
    globalThis.fetch = () => assert.fail('the submit page must not make requests');
    try {
        const location = {
            hash: fragment, search: '?filename=../../.github/workflows/x.yml&value=evil',
            pathname: '/spool-audio-chains/submit/', href: 'ignored'
        };
        const { window, elements } = fakeWindow(location);
        await main(window);
        assert.equal(elements.get('open').href, expected);
        assert.equal(elements.get('file').textContent, text);
        assert.equal(elements.get('chain').hidden, false);
        assert.equal(elements.get('problem'), undefined);
    } finally {
        globalThis.fetch = original;
    }
});

test('rejects slugs that could name another path', async () => {
    for (const slug of ['../x', 'a/b', 'UPPER', 'ab', 'x'.repeat(49), 'trailing-']) {
        const file = JSON.stringify({ format: 1, slug, name: 'n', chain: 'volume=volume=1' });
        const hash = '#c=' + deflateSync(Buffer.from(file)).toString('base64url');
        await assert.rejects(chainFromFragment(hash), slug);
    }
});

test('rejects missing and damaged fragments', async () => {
    for (const hash of ['', '#', '#x=abc', '#c=', '#c=not+base64', '#c=' + Buffer.from('plain').toString('base64url')])
        await assert.rejects(chainFromFragment(hash), hash);
});

test('falls back to pasting when the link would be too long', () => {
    const chain = { slug: 'long-chain', name: 'Long' };
    const long = 'x'.repeat(maximumUrl);
    const { url, paste } = proposal(chain, long);
    assert.equal(paste, true);
    assert.ok(!url.includes('value='));
    assert.ok(url.includes('filename=chains%2Flong-chain.json'));
});

test('shows a problem instead of a link without a chain', async () => {
    const { window, elements } = fakeWindow({ hash: '' });
    await main(window);
    assert.equal(elements.get('problem').hidden, false);
    assert.equal(elements.get('open'), undefined);
});
