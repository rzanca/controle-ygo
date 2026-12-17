export function extrairNomeBuscaLiga(nomeCarta) {
  let nome = String(nomeCarta || '').trim();
  if (!nome) return '';
  if (nome.includes(' / ')) {
    nome = nome.split(' / ')[0].trim();
  }
  nome = nome
    .replace(/\((?:extended|alt(?:ernate)?|full|overframe|arte\s+estendida|arte\s+alternativa)[^)]*\)/gi, '')
    .replace(/\s+/g, ' ')
    .trim();
  return nome;
}

export function abrirConsultaLigaYugioh(nomeCarta, codigoCarta = '') {
  const termo = extrairNomeBuscaLiga(nomeCarta) || String(codigoCarta || '').trim();
  if (!termo) return;
  const url = `https://www.ligayugioh.com.br/?view=cards/search&card=${encodeURIComponent(termo)}`;
  window.open(url, '_blank', 'noopener');
}
