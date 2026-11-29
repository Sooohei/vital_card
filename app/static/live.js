// リアルタイム更新：一定間隔でいまのページを取得し直し、data-live の付いた部分だけを差し替える。
// 入力中のフォームや地図は data-live を付けていないので、触っている途中で消えることはない。
(() => {
  const INTERVAL_MS = 10000;
  let timer = null;
  let busy = false;

  const refresh = async () => {
    if (busy || document.hidden) return;
    busy = true;
    try {
      const res = await fetch(location.href, { cache: "no-store", credentials: "same-origin" });
      if (!res.ok) return;
      const next = new DOMParser().parseFromString(await res.text(), "text/html");
      for (const current of document.querySelectorAll("[data-live]")) {
        const fresh = next.querySelector(`[data-live="${current.dataset.live}"]`);
        if (!fresh || fresh.innerHTML === current.innerHTML) continue;
        current.innerHTML = fresh.innerHTML;
        window.VitalBurn?.animate(current);
      }
    } catch (_) {
      // 通信できないときは何もしない（次の周期で再試行する）
    } finally {
      busy = false;
    }
  };

  const start = () => {
    if (timer === null) timer = setInterval(refresh, INTERVAL_MS);
  };
  const stop = () => {
    clearInterval(timer);
    timer = null;
  };

  // タブが見えていないときは止め、戻ってきたらすぐ最新にする
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stop();
    } else {
      refresh();
      start();
    }
  });
  start();
})();
