// 前回このカードを見たときより燃え進んでいたら、前回の形からいまの形へ燃え落ちる様子を見せる。
// 前回の段階はこの端末のブラウザにだけ保存する（保存できない環境では演出を省く）。
(() => {
  const STAGES = ["fresh", "scorched", "half", "dying", "ash"];
  const key = (id) => `vital-stage:${id}`;

  const load = (id) => {
    try { return localStorage.getItem(key(id)); } catch (_) { return null; }
  };
  const save = (id, stage) => {
    try { localStorage.setItem(key(id), stage); } catch (_) {}
  };

  for (const card of document.querySelectorAll(".card[data-card]")) {
    const id = card.dataset.card;
    const now = card.dataset.stage;
    const before = load(id);
    save(id, now);

    const burnedFurther = before && STAGES.indexOf(before) >= 0 && STAGES.indexOf(before) < STAGES.indexOf(now);
    if (!burnedFurther || matchMedia("(prefers-reduced-motion: reduce)").matches) continue;

    // いったん前回の形に戻してから、次のフレームでいまの形にすると、CSS の transition で燃え落ちる
    card.style.transition = "none";
    card.classList.replace(`burn-${now}`, `burn-${before}`);
    void card.offsetWidth;  // スタイルを確定させる
    card.style.transition = "";
    requestAnimationFrame(() => card.classList.replace(`burn-${before}`, `burn-${now}`));
  }
})();
