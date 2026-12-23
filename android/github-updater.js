(() => {
  'use strict';

  const repository = 'Lagom233/XJTU-gongcai';
  const pages = 'https://lagom233.github.io/XJTU-gongcai/';
  const ids = ['course', 'terms', 'exam-bank', 'mistake-slides', 'kp-supplements', 'kb-data', 'exam-papers'];
  const imagePath = /^figures\/[a-z\d_.-]+\.(?:webp|png|jpe?g)$/i;
  const shaPattern = /^[a-f0-9]{40}$/;
  const MiB = 1024 * 1024;

  function requireValue(condition, message = 'GitHub 内容格式不兼容') {
    if (!condition) throw new Error(message);
  }

  async function bytes(url, limit, signal) {
    const response = await fetch(url, {
      cache: 'no-store', credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer', signal,
    });
    if (response.status === 403 || response.status === 429) throw new Error('GitHub 暂时限制访问，请稍后再试');
    requireValue(response.ok, `GitHub 返回 HTTP ${response.status}`);
    requireValue(Number(response.headers.get('content-length')) <= limit, '更新文件过大');
    if (!response.body?.getReader) {
      const value = new Uint8Array(await response.arrayBuffer());
      requireValue(value.length <= limit, '更新文件过大');
      return value;
    }
    const reader = response.body.getReader();
    const chunks = [];
    let length = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      length += value.length;
      if (length > limit) {
        await reader.cancel();
        throw new Error('更新文件过大');
      }
      chunks.push(value);
    }
    const result = new Uint8Array(length);
    let offset = 0;
    for (const chunk of chunks) {
      result.set(chunk, offset);
      offset += chunk.length;
    }
    return result;
  }

  const decode = new TextDecoder('utf-8', { fatal: true });
  const json = async (url, limit, signal) => JSON.parse(decode.decode(await bytes(url, limit, signal)));

  async function githubFile(commit, entry, limit, signal) {
    const content = await bytes(`${pages}${entry.path}?v=${commit}`, limit, signal);
    requireValue(content.length === entry.size, '更新文件长度校验失败');
    const prefix = new TextEncoder().encode(`blob ${content.length}\0`);
    const gitBlob = new Uint8Array(prefix.length + content.length);
    gitBlob.set(prefix);
    gitBlob.set(content, prefix.length);
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-1', gitBlob));
    const hash = Array.from(digest, byte => byte.toString(16).padStart(2, '0')).join('');
    requireValue(hash === entry.sha, '更新文件哈希校验失败');
    return content;
  }

  async function findRelease(signal) {
    const response = await json(`${pages}app-update.json`, MiB, signal);
    const commit = response.indexSha;
    const index = { path: 'index.html', sha: response.indexSha, size: response.indexSize };
    const pictures = Object.entries(response.figureShas || {}).map(([path, sha]) => ({
      path, sha, size: response.figureSizes?.[path],
    }));
    const fits = (entry, cap) => shaPattern.test(entry?.sha) && Number.isSafeInteger(entry.size) && entry.size > 0 && entry.size <= cap;
    requireValue(shaPattern.test(commit) && fits(index, 8 * MiB) && pictures.length > 0 && pictures.length <= 1000);
    requireValue(pictures.every(entry => fits(entry, 6 * MiB)) && pictures.reduce((n, entry) => n + entry.size, 0) <= 65 * MiB);
    return { commit, index, pictures };
  }

  function equalContent(release, known) {
    return release.index.sha === known.indexSha && release.pictures.length === Object.keys(known.figureShas).length &&
      release.pictures.every(entry => entry.sha === known.figureShas[entry.path]);
  }

  function parseBlocks(html, release) {
    const page = new DOMParser().parseFromString(html, 'text/html');
    const blocks = {};
    const paths = new Set(release.pictures.map(entry => entry.path));
    for (const id of ids) {
      const elements = page.querySelectorAll(`script[type="application/json"]#${id}`);
      requireValue(elements.length === 1);
      const value = JSON.parse(elements[0].textContent);
      if (id === 'kb-data') {
        requireValue(value && Array.isArray(value.points) && value.points.length && value.chapters && value.lectures);
      } else if (id === 'kp-supplements') {
        requireValue(value && typeof value === 'object' && !Array.isArray(value));
      } else {
        requireValue(Array.isArray(value) && value.length && value.every(row => row && typeof row === 'object'));
      }
      for (const path of elements[0].textContent.match(/figures\/[a-z\d_.-]+\.(?:webp|png|jpe?g)/gi) || []) {
        requireValue(paths.has(path), 'GitHub 更新缺少正文所需配图');
      }
      blocks[id] = value;
    }
    return blocks;
  }

  function asPicture(content, path) {
    const ascii = (start, end) => String.fromCharCode(...content.subarray(start, end));
    let type;
    if (/\.webp$/i.test(path) && ascii(0, 4) === 'RIFF' && ascii(8, 12) === 'WEBP') type = 'image/webp';
    if (/\.png$/i.test(path) && content[0] === 0x89 && ascii(1, 4) === 'PNG') type = 'image/png';
    if (/\.jpe?g$/i.test(path) && content[0] === 0xff && content[1] === 0xd8 && content[2] === 0xff) type = 'image/jpeg';
    requireValue(type, '配图格式校验失败');
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(new Blob([content], { type }));
    });
  }

  async function download(release, baseline, known, signal, onProgress) {
    let blocks = null;
    if (release.index.sha !== baseline.indexSha) {
      blocks = release.index.sha === known.indexSha ? known.blocks :
        parseBlocks(decode.decode(await githubFile(release.commit, release.index, 8 * MiB, signal)), release);
    }
    const figureShas = {};
    const updatedFigures = {};
    const need = [];
    for (const entry of release.pictures) {
      figureShas[entry.path] = entry.sha;
      if (baseline.figureShas[entry.path] === entry.sha) continue;
      if (known.figureShas[entry.path] === entry.sha && known.updatedFigures?.[entry.path]) {
        updatedFigures[entry.path] = known.updatedFigures[entry.path];
      } else {
        need.push(entry);
      }
    }
    let next = 0;
    let completed = 0;
    onProgress(completed, need.length);
    const workers = Array.from({ length: Math.min(5, need.length) }, async () => {
      while (next < need.length) {
        const entry = need[next++];
        const image = await githubFile(release.commit, entry, 6 * MiB, signal);
        updatedFigures[entry.path] = await asPicture(image, entry.path);
        onProgress(++completed, need.length);
      }
    });
    await Promise.all(workers);
    return { commit: release.commit, indexSha: release.index.sha, figureShas, blocks, updatedFigures };
  }

  function openDatabase() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open('materials-github-content-v1', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('snapshots');
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
      request.onblocked = () => reject(new Error('本地存储暂时被占用'));
    });
  }

  async function accessSnapshot(newSnapshot) {
    const database = await openDatabase();
    try {
      return await new Promise((resolve, reject) => {
        const write = newSnapshot !== undefined;
        const transaction = database.transaction('snapshots', write ? 'readwrite' : 'readonly');
        const store = transaction.objectStore('snapshots');
        const request = write ? store.put(newSnapshot, 'active') : store.get('active');
        transaction.oncomplete = () => resolve(request.result);
        transaction.onabort = () => reject(transaction.error || new Error('本地存储写入失败'));
        transaction.onerror = () => reject(transaction.error || request.error);
      });
    } finally {
      database.close();
    }
  }

  function useSnapshot(snapshot, baseline) {
    if (!snapshot || !shaPattern.test(snapshot.commit) || !shaPattern.test(snapshot.indexSha) || !snapshot.figureShas) return null;
    if (snapshot.indexSha !== baseline.indexSha && !ids.every(id => snapshot.blocks?.[id])) return null;
    const figures = Object.entries(snapshot.figureShas);
    if (!figures.length || !figures.every(([path, sha]) => imagePath.test(path) && shaPattern.test(sha) &&
      (baseline.figureShas[path] === sha || /^data:image\//.test(snapshot.updatedFigures?.[path])))) return null;
    return snapshot;
  }

  function report(error) {
    return error.name === 'AbortError' || error instanceof TypeError ? '暂时无法连接 GitHub，请稍后重试' :
      (error.message || '更新失败');
  }

  async function start(render) {
    const button = document.getElementById('app-update-open');
    const panel = document.getElementById('app-update-panel');
    const action = document.getElementById('app-update-check');
    const status = document.getElementById('app-update-status');
    const version = document.getElementById('app-update-version');
    const baseline = JSON.parse(document.getElementById('app-update-baseline').textContent);
    const saved = await Promise.race([
      accessSnapshot().then(snapshot => useSnapshot(snapshot, baseline)).catch(() => null),
      new Promise(resolve => setTimeout(() => resolve(null), 1600)),
    ]);
    let known = saved || baseline;
    if (saved) {
      const builtIn = JSON.parse(document.getElementById('files').textContent);
      const figures = {};
      for (const [path, sha] of Object.entries(saved.figureShas)) {
        figures[path] = sha === baseline.figureShas[path] ? builtIn[path] : saved.updatedFigures[path];
      }
      render({ ...(saved.blocks || {}), files: figures });
    } else {
      render({});
    }
    version.textContent = saved ? `当前为 GitHub 内容 ${saved.commit.slice(0, 8)}` : '当前为安装包内置内容';

    button.addEventListener('click', () => panel.showModal());
    document.getElementById('app-update-close').addEventListener('click', () => panel.close());
    let pending = null;
    let busy = false;
    let ready = false;

    async function check(apply, automatic = false) {
      if (busy) return;
      busy = true;
      action.disabled = true;
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), apply ? 180000 : 13000);
      status.textContent = '正在检查 GitHub 内容…';
      try {
        pending = await findRelease(controller.signal);
        try { localStorage.setItem('materials.lastGitHubCheck', String(Date.now())); } catch {}
        if (equalContent(pending, known)) {
          status.textContent = '当前内容已是最新';
          button.textContent = '更新';
        } else if (!apply) {
          status.textContent = '有新内容可下载';
          button.textContent = '有更新';
        } else {
          const snapshot = await download(pending, baseline, known, controller.signal, (done, total) => {
            status.textContent = total ? `正在下载更新配图 ${done}/${total}…` : '正在校验更新内容…';
          });
          await accessSnapshot(snapshot);
          known = snapshot;
          ready = true;
          action.textContent = '应用更新';
          status.textContent = '更新已保存，可立即应用，也会在下次打开时生效';
          button.textContent = '可更新';
          if (automatic) location.reload();
        }
      } catch (error) {
        if (apply || panel.open) status.textContent = `${report(error)}。当前内容仍可离线使用。`;
        else status.textContent = '可手动检查更新';
      } finally {
        clearTimeout(timer);
        controller.abort();
        action.disabled = false;
        busy = false;
      }
    }

    action.addEventListener('click', () => {
      if (ready) location.reload();
      else void check(true);
    });
    let lastCheck = 0;
    try { lastCheck = Number(localStorage.getItem('materials.lastGitHubCheck')) || 0; } catch {}
    if (navigator.onLine !== false && Date.now() - lastCheck > 6 * 60 * 60 * 1000) {
      setTimeout(() => void check(true, true), 1200);
    }
    document.addEventListener('visibilitychange', () => {
      let checked = 0;
      try { checked = Number(localStorage.getItem('materials.lastGitHubCheck')) || 0; } catch {}
      if (!document.hidden && navigator.onLine !== false && Date.now() - checked > 6 * 60 * 60 * 1000) {
        void check(true, true);
      }
    });
  }

  if (typeof module === 'object' && module.exports) {
    module.exports = { findRelease, equalContent, download, useSnapshot };
  } else {
    window.startMaterialsApp = start;
  }
})();
