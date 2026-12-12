// SPDX-License-Identifier: MPL-2.0
// Spool sends a chain here as #c=<base64url zlib stream>. The fragment never
// leaves the browser: this page makes no requests and reads nothing else from
// its address. It only builds GitHub's "new file" link, which forks this
// repository and offers a pull request.
export const repository = 'spool-player/spool-audio-chains';
// Measured 2026-12-13: a signed-out visitor keeps the prefilled form through
// GitHub's login redirect only below about 4.5 KB; above that it is dropped.
export const maximumUrl = 4000;
const maximumFragment = 64 * 1024;
const slugPattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function base64url(text) {
    const padded = text.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((text.length + 3) % 4);
    const binary = atob(padded);
    return Uint8Array.from(binary, c => c.charCodeAt(0));
}

export async function chainFromFragment(hash) {
    if (typeof hash !== 'string' || !hash.startsWith('#c=') || hash.length > maximumFragment)
        throw new Error('This page needs a chain from Spool. Open it from Share to catalog.');
    const encoded = hash.slice(3);
    if (!/^[A-Za-z0-9_-]+$/.test(encoded))
        throw new Error('The chain in this link is damaged.');
    let text;
    try {
        const stream = new Blob([base64url(encoded)]).stream().pipeThrough(new DecompressionStream('deflate'));
        text = await new Response(stream).text();
    } catch {
        throw new Error('The chain in this link is damaged.');
    }
    let chain;
    try {
        chain = JSON.parse(text);
    } catch {
        throw new Error('The chain in this link is damaged.');
    }
    if (!chain || typeof chain !== 'object' || chain.format !== 1 || typeof chain.name !== 'string'
        || typeof chain.chain !== 'string' || typeof chain.slug !== 'string' || chain.slug.length < 3
        || chain.slug.length > 48 || !slugPattern.test(chain.slug))
        throw new Error('This chain needs a newer version of this page, or Spool sent something else.');
    return { text, chain };
}

export function proposal(chain, text) {
    const base = `https://github.com/${repository}/new/main`;
    const filename = `chains/${chain.slug}.json`;
    const message = `Add chain: ${chain.name}`;
    const full = `${base}?filename=${encodeURIComponent(filename)}&value=${encodeURIComponent(text)}`
        + `&message=${encodeURIComponent(message)}`;
    if (full.length <= maximumUrl)
        return { url: full, paste: false };
    // Too long for GitHub's address limit: open the form with the name only.
    return { url: `${base}?filename=${encodeURIComponent(filename)}&message=${encodeURIComponent(message)}`,
        paste: true };
}

function show(document, id, visible) {
    document.getElementById(id).hidden = !visible;
}

export async function main(window) {
    const document = window.document;
    let result;
    try {
        result = await chainFromFragment(window.location.hash);
    } catch (error) {
        document.getElementById('problem').textContent = error.message;
        show(document, 'problem', true);
        return;
    }
    const { chain, text } = result;
    const { url, paste } = proposal(chain, text);
    document.getElementById('name').textContent = chain.name;
    document.getElementById('description').textContent = chain.description || '';
    document.getElementById('file').textContent = text;
    document.getElementById('filename').textContent = `chains/${chain.slug}.json`;
    const open = document.getElementById('open');
    const consent = document.getElementById('consent');
    open.href = url;
    consent.addEventListener('change', () => {
        open.toggleAttribute('aria-disabled', !consent.checked);
        open.classList.toggle('disabled', !consent.checked);
    });
    open.addEventListener('click', event => {
        if (!consent.checked)
            event.preventDefault();
    });
    show(document, 'paste', paste);
    document.getElementById('copy').addEventListener('click', () => window.navigator.clipboard.writeText(text));
    show(document, 'chain', true);
}

if (typeof window !== 'undefined' && window.document)
    main(window);
