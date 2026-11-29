(() => {
  const button = document.getElementById('offline-download');
  const status = document.getElementById('offline-status');
  if (!('serviceWorker' in navigator) || !/^https?:$/.test(location.protocol)) return;

  async function prepare() {
    try {
      await navigator.serviceWorker.register('./sw.js');
      const registration = await navigator.serviceWorker.ready;
      button.hidden = false;
      button.addEventListener('click', () => {
        const channel = new MessageChannel();
        button.disabled = true;
        status.textContent = '正在下载离线资料…';
        channel.port1.onmessage = ({data}) => {
          if (data.state === 'progress') {
            status.textContent = `正在下载配图 ${data.loaded}/${data.total}`;
            return;
          }
          button.disabled = false;
          status.textContent = data.state === 'ready'
            ? '离线资料已就绪'
            : '下载中断，联网后可继续';
          channel.port1.close();
        };
        registration.active.postMessage('download-offline', [channel.port2]);
      });
    } catch (error) {
      console.warn('离线功能暂时不可用', error);
    }
  }

  prepare();
})();
