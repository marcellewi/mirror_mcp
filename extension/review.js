const el = (id) => document.getElementById(id);
const form = document.querySelector("form");
async function loadDraft() {
  if (!location.hash) return;
  let draft;
  try { draft = await chrome.runtime.sendMessage({token: location.hash.slice(1)}); }
  catch { draft = null; }
  history.replaceState(null, "", location.pathname);
  if (!draft) {
    el("status").textContent = "La selección venció. Podés volver a seleccionarla.";
    return;
  }
  el("source").value = draft.source;
  el("thread").value = draft.thread;
  el("body").value = draft.text;
}
loadDraft();
el("clear").addEventListener("click", () => {
  form.reset();
  el("status").textContent = "Fragmento descartado.";
});
form.addEventListener("submit", (e) => {
  e.preventDefault();
  const at = el("when").value.trim();
  if (at && (!/(Z|[+-]\d\d:\d\d)$/i.test(at) || Number.isNaN(Date.parse(at)))) {
    el("status").textContent = "Ingresá una fecha con zona horaria o dejala vacía.";
    return;
  }
  const text = el("body").value.trim();
  const thread = el("thread").value.trim();
  if (!el("mine").checked || !text || !thread) return;
  const item = {schema: "mirror.selection.v1", source: el("source").value,
    thread, text, at: at ? new Date(at).toISOString() : null, own_words: true};
  const url = URL.createObjectURL(new Blob([JSON.stringify(item)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "mirror-selection.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
  form.reset();
  el("status").textContent = "Archivo preparado. Mirror pedirá permiso al importarlo.";
});
