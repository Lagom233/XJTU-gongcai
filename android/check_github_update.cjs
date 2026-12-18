const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { findRelease, equalContent, download, useSnapshot } = require('./github-updater.js');

const repo = 'Lagom233/XJTU-gongcai';
const site = require('node:fs').existsSync(resolve(__dirname, '../index.html')) ? '..' : '../materials-publish-current/github-pages';
const figureRoot = site === '..' ? site : '../materials-github-sync';
const sha = 'a'.repeat(40);
const treeSha = 'b'.repeat(40);
const page = readFileSync(resolve(__dirname, site, 'index.html'), 'utf8');
const figure = 'figures/cover.webp';
const picture = readFileSync(resolve(__dirname, figureRoot, figure));
const imageNames = JSON.parse(readFileSync(resolve(__dirname, site, 'offline-assets.json'), 'utf8'));
const object = (path, data) => ({
  path, type: 'blob', mode: '100644', size: data.length,
  sha: createHash('sha1').update(`blob ${data.length}\0`).update(data).digest('hex'),
});
const imageEntries = imageNames.map(path => object(path, readFileSync(resolve(__dirname, figureRoot, path))));
assert.equal(imageEntries.length, 430);
const baseline = { indexSha: object('index.html', Buffer.from(page)).sha,
  figureShas: Object.fromEntries(imageEntries.map(entry => [entry.path, entry.sha])) };
const pattern = /(<script type="application\/json" id="course">)([\s\S]*?)(<\/script>)/;
const updatedPage = Buffer.from(page.replace(pattern, (_, start, data, end) => {
  const rows = JSON.parse(data);
  rows[0].title += '（测试新内容）';
  return start + JSON.stringify(rows).replaceAll('</', '<\\/') + end;
}));
const updatedPicture = Buffer.concat([picture, Buffer.from('fixture')]);
const pages = 'https://lagom233.github.io/XJTU-gongcai/';
const requested = [];
let corrupt = false;

global.DOMParser = class {
  parseFromString(html) {
    return { querySelectorAll(selector) {
      const id = selector.split('#')[1];
      return Array.from(html.matchAll(new RegExp(`<script type="application/json" id="${id}">([\\s\\S]*?)</script>`, 'g')),
        match => ({ textContent: match[1] }));
    } };
  }
};
global.FileReader = class {
  async readAsDataURL(blob) {
    this.result = `data:${blob.type};base64,${Buffer.from(await blob.arrayBuffer()).toString('base64')}`;
    this.onload();
  }
};
global.fetch = async url => {
  requested.push(url);
  const newIndex = object('index.html', updatedPage);
  const newImages = imageEntries.map(entry => entry.path === figure ? object(figure, updatedPicture) : entry);
  if (url === `${pages}app-update.json`) return Response.json({
    indexSha: newIndex.sha, indexSize: newIndex.size,
    figureShas: Object.fromEntries(newImages.map(entry => [entry.path, entry.sha])),
    figureSizes: Object.fromEntries(newImages.map(entry => [entry.path, entry.size])),
  });
  if (url === `${pages}index.html?v=${newIndex.sha}`) return new Response(updatedPage);
  if (url === `${pages}${figure}?v=${newIndex.sha}`) return new Response(corrupt ? Buffer.alloc(updatedPicture.length) : updatedPicture);
  throw new Error(`Unexpected request ${url}`);
};

(async () => {
  const release = await findRelease(new AbortController().signal);
  assert.equal(release.commit, sha);
  assert(!equalContent(release, baseline));
  const progress = [];
  const result = await download(release, baseline, baseline, undefined, (done, total) => progress.push([done, total]));
  assert(result.blocks.course[0].title.endsWith('（测试新内容）'));
  assert.deepEqual(Object.keys(result.updatedFigures), [figure]);
  assert.deepEqual(progress, [[0, 1], [1, 1]]);
  assert.equal(requested.filter(url => url.startsWith(`${pages}figures/`)).length, 1);
  assert(equalContent(release, result));
  assert(useSnapshot(structuredClone(result), baseline));
  assert.equal(useSnapshot({ ...result, updatedFigures: {} }, baseline), null);

  corrupt = true;
  await assert.rejects(download(release, baseline, baseline, undefined, () => {}), /哈希校验失败/);
  console.log('Pages update fixture passed: six study datasets, changed-image-only download and hash failure rejection');
})().catch(error => { console.error(error); process.exitCode = 1; });
