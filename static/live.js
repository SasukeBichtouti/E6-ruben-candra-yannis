// Recharge la page quand un nouvel événement arrive, sans interrompre une saisie.
const url = document.currentScript.dataset.url;
let last = null;
async function check() {
  if (document.hidden) return;
  try {
    const data = await (await fetch(url)).json();
    const typing = document.activeElement.matches('input, select, textarea');
    if (last !== null && data.last !== last && !typing) location.reload();
    if (last === null) last = data.last;
  } catch (e) { /* hors ligne ou session expirée : on réessaiera */ }
}
check();
setInterval(check, 1000);
