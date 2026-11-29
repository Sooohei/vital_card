// モーダル（<dialog>）の開閉。data-open-dialog="ID" のボタンで開き、
// data-close-dialog のボタン・背景のクリック・Esc（ブラウザ標準）で閉じる。
(() => {
  document.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-open-dialog]");
    if (opener) {
      document.getElementById(opener.dataset.openDialog)?.showModal();
      return;
    }
    if (event.target.closest("[data-close-dialog]")) {
      event.target.closest("dialog")?.close();
      return;
    }
    // ダイアログ本体の外側（背景）をクリックしたら閉じる
    if (event.target instanceof HTMLDialogElement) event.target.close();
  });
})();
