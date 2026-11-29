// 前回このカードを見たときより燃え進んでいたら、前回の形からいまの形へ燃え落ちる様子を見せる。
// 前回の段階はこの端末のブラウザにだけ保存する（保存できない環境では演出を省く）。
// live.js が画面の一部を差し替えたときにも呼べるよう、window.VitalBurn.animate として公開する。
(() => {
  const key = (id) => `vital-stage:${id}`;

  const load = (id) => {
    try { return localStorage.getItem(key(id)); } catch (_) { return null; }
  };
  const save = (id, stage) => {
    try { localStorage.setItem(key(id), stage); } catch (_) {}
  };

  const animate = (root = document) => {
    for (const card of root.querySelectorAll(".card[data-card]")) {
      const id = card.dataset.card;
      // 段階は燃え残っている割合（10＝無傷、0＝灰）。数字が小さくなっていたら燃え進んでいる
      const now = card.dataset.stage;
      const before = load(id);
      save(id, now);

      const burnedFurther = before !== null && /^\d+$/.test(before) && Number(before) > Number(now);
      if (!burnedFurther || matchMedia("(prefers-reduced-motion: reduce)").matches) continue;

      // いったん前回の形に戻してから、次のフレームでいまの形にすると、CSS の transition で燃え落ちる
      card.style.transition = "none";
      card.classList.replace(`burn-${now}`, `burn-${before}`);
      void card.offsetWidth;  // スタイルを確定させる
      card.style.transition = "";
      requestAnimationFrame(() => card.classList.replace(`burn-${before}`, `burn-${now}`));
    }
  };

  window.VitalBurn = { animate };
  animate();
})();
