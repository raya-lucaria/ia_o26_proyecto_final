// Service worker de Genevieve (Día 10).
//
// Qué hace: guarda SOLO archivos públicos y fijos (estilos, íconos y la
// página "sin conexión"). Cuando no hay internet, muestra esa página.
//
// Qué NO hace, a propósito: nunca guarda páginas ni archivos de la
// artista (perfil, material, propuestas). Así, en un teléfono compartido
// o perdido, la caché no contiene nada privado.

// Cambiar la versión borra las cachés anteriores al activarse.
const CACHE = "genevieve-v12";
const PUBLIC_FILES = ["/static/app.css", "/tema.css", "/static/offline.html", "/static/logo-mark.svg", "/static/icon-192.png", "/static/iconos.svg", "/static/pentagrama.svg"];

self.addEventListener("install", function (event) {
  event.waitUntil(caches.open(CACHE).then(function (cache) { return cache.addAll(PUBLIC_FILES); }));
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  // Borra las cachés de versiones anteriores.
  event.waitUntil(caches.keys().then(function (names) {
    return Promise.all(names.filter(function (n) { return n !== CACHE; }).map(function (n) { return caches.delete(n); }));
  }));
  self.clients.claim();
});

self.addEventListener("fetch", function (event) {
  const request = event.request;
  // Solo se toca lo que es GET. Un formulario enviado (POST) lo manda el navegador directo:
  // Safari en iPhone pierde los archivos de un formulario si el service worker lo reenvía,
  // y la subida llegaba sin fotos ni videos (error 422).
  if (request.method !== "GET") { return; }
  // Páginas: siempre de la red; sin conexión, la página "sin conexión".
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(function () { return caches.match("/static/offline.html"); }));
    return;
  }
  // Archivos públicos de la lista: PRIMERO LA RED (así cada cambio de diseño
  // llega enseguida) y se guarda la copia nueva; la caché solo sirve sin conexión.
  // Todo lo demás va a la red y no se guarda.
  const url = new URL(request.url);
  if (url.origin === self.location.origin && PUBLIC_FILES.includes(url.pathname)) {
    event.respondWith(fetch(request).then(function (response) {
      const copy = response.clone();
      caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
      return response;
    }).catch(function () { return caches.match(request); }));
  }
});
