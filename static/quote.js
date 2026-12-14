// Estimation seulement : Python recalcule et valide le montant côté serveur.
const quote = document.querySelector('#quote');
const quantity = document.querySelector('#quantity');
function estimate() {
  const q = Number(quantity.value), p = Number(quote.dataset.price);
  if (!Number.isInteger(q) || q < 1 || q > Number(quantity.max) || p > 100000) {
    quote.textContent = 'Ordre indisponible : vérifie la quantité ou demande une réinitialisation.';
    return;
  }
  const bound = n => Math.max(100, Math.min(100000, Math.floor((n + 50) / 100)));
  const format = n => (n / 100).toLocaleString('fr-FR', {minimumFractionDigits:2, maximumFractionDigits:2}) + ' ◈';
  quote.textContent = `Achat estimé : ${format(bound(p * (100 + q)) * q)} · Vente estimée : ${format(bound(p * (100 - q)) * q)}`;
}
quantity.addEventListener('input', estimate);
estimate();
