// Registra el service worker (sw.js) para que Genevieve se pueda instalar
// como app en el teléfono y muestre una página sin conexión.
// Es todo el JavaScript de la app, y las páginas funcionan sin él.
if ("serviceWorker" in navigator) {
  window.addEventListener("load", function () {
    navigator.serviceWorker.register("/sw.js").catch(function () {
      // Si falla (p. ej. en un navegador antiguo), la web sigue funcionando igual.
    });
  });
}

// Botones "Copiar" (data-copiar="id del texto"): copian el pie para pegarlo en Instagram.
// Sin JavaScript, el texto sigue ahí para seleccionarlo a mano.
document.addEventListener("click", function (event) {
  const button = event.target.closest("[data-copiar]");
  if (!button) { return; }
  const field = document.getElementById(button.getAttribute("data-copiar"));
  if (!field || !navigator.clipboard) { return; }
  navigator.clipboard.writeText(field.value).then(function () {
    button.textContent = button.getAttribute("data-copiado") || "✓";
  });
});

// "Atrás" (data-atras): si se llegó desde otra página de Genevieve, regresa a ella como el
// botón del navegador; si no (enlace directo, app recién abierta), el enlace lleva a la
// sección anterior lógica que ya trae en su href.
document.addEventListener("click", function (event) {
  const link = event.target.closest("[data-atras]");
  if (!link) { return; }
  let sameSite = false;
  try { sameSite = document.referrer && new URL(document.referrer).origin === location.origin; } catch (error) { /* referrer raro */ }
  if (sameSite && history.length > 1) {
    event.preventDefault();
    history.back();
  }
});

// Menú (data-menu): en pantallas anchas queda abierto como columna fija a la izquierda;
// en el teléfono empieza cerrado y se cierra solo al elegir una sección.
(function () {
  const menu = document.querySelector("[data-menu]");
  if (!menu || !window.matchMedia) { return; }
  const wide = window.matchMedia("(min-width: 1100px)");
  const sync = function () { menu.open = wide.matches; };
  sync();
  if (wide.addEventListener) { wide.addEventListener("change", sync); }
  menu.addEventListener("click", function (event) {
    if (!wide.matches && event.target.closest(".menu-panel a")) { menu.open = false; }
  });
})();

// Subida con progreso (data-subida): en lugar de una página que solo "carga", una barra que
// dice cuánto lleva. Al terminar se muestra la misma página que daría el formulario normal.
document.addEventListener("submit", function (event) {
  const form = event.target.closest("[data-subida]");
  if (!form || !window.XMLHttpRequest || !window.FormData) { return; }
  event.preventDefault();
  if (form.dataset.s3 === "1" && s3Possible()) { s3UploadAll(form); return; }
  const button = form.querySelector("button[type=submit]");
  if (button) { button.disabled = true; }
  let box = form.querySelector(".subida-progreso");
  if (!box) {
    box = document.createElement("div");
    box.className = "subida-progreso";
    box.setAttribute("role", "status");
    box.innerHTML = '<progress max="100" value="0"></progress><p class="tenue"></p>';
    form.appendChild(box);
  }
  const bar = box.querySelector("progress");
  const label = box.querySelector("p");
  const mb = function (bytes) { return (bytes / 1048576).toFixed(1); };
  const request = new XMLHttpRequest();
  request.upload.addEventListener("progress", function (e) {
    if (!e.lengthComputable) { return; }
    const pct = Math.round((e.loaded / e.total) * 100);
    bar.value = pct;
    label.textContent = form.dataset.textoSubiendo.replace("{pct}", pct)
      .replace("{hecho}", mb(e.loaded)).replace("{total}", mb(e.total));
  });
  request.upload.addEventListener("load", function () {
    bar.removeAttribute("value");  // Sin valor: barra "en espera" mientras el servidor guarda.
    label.textContent = form.dataset.textoGuardando;
  });
  request.addEventListener("load", function () {
    // La respuesta es la página de la biblioteca (con los avisos de lo que se guardó).
    document.open();
    document.write(request.responseText);
    document.close();
  });
  request.addEventListener("error", function () {
    label.textContent = form.dataset.textoError;
    if (button) { button.disabled = false; }
  });
  request.open("POST", form.action);
  request.send(new FormData(form));
});

// Subida directa a S3 en pedazos (data-s3, Paso 44). Cada archivo, uno a la vez, viaja en
// pedazos de 16 MB directo al bucket; cada pedazo lleva su huella sha256 (S3 rechaza bytes que no
// coinciden) y se reintenta solo si falla. Genevieve firma cada pedazo y, al final, lo encola.
function s3Possible() {
  return !!(window.fetch && window.crypto && window.crypto.subtle && window.Blob && Blob.prototype.slice &&
            Blob.prototype.arrayBuffer);
}

const S3_RETRIES = 4;  // intentos por pedazo (con espera creciente: 1, 2, 4 s)

function s3Post(url, csrf, body) {
  return fetch(url, {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(Object.assign({ csrf_token: csrf }, body || {}))
  }).then(function (response) {
    return response.json().catch(function () { return {}; }).then(function (data) {
      if (response.ok) { return data; }
      if (data.redirect) { window.location.href = data.redirect; }
      const error = new Error(data.error || "");
      error.fatal = response.status < 500;  // 4xx: reintentar no lo arregla
      throw error;
    });
  });
}

function s3Base64(buffer) {
  const bytes = new Uint8Array(buffer);
  let text = "";
  for (let i = 0; i < bytes.length; i++) { text += String.fromCharCode(bytes[i]); }
  return btoa(text);
}

function s3Wait(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }

// Sube UN pedazo a S3 con su permiso firmado; onProgress recibe los bytes que lleva.
function s3Put(url, blob, checksum, onProgress) {
  return new Promise(function (resolve, reject) {
    const request = new XMLHttpRequest();
    request.open("PUT", url);
    request.setRequestHeader("x-amz-checksum-sha256", checksum);
    request.upload.addEventListener("progress", function (e) { onProgress(e.loaded); });
    request.addEventListener("load", function () {
      if (request.status >= 200 && request.status < 300) { resolve(); }
      else { reject(new Error("S3 " + request.status)); }
    });
    request.addEventListener("error", function () { reject(new Error("red")); });
    request.send(blob);
  });
}

async function s3UploadPart(info, file, number, csrf, onProgress) {
  const start = (number - 1) * info.part_size;
  const blob = file.slice(start, Math.min(start + info.part_size, file.size));
  const checksum = s3Base64(await crypto.subtle.digest("SHA-256", await blob.arrayBuffer()));
  for (let attempt = 1; ; attempt++) {
    try {
      // Un permiso nuevo en cada intento: el anterior pudo vencer (15 min).
      const signed = await s3Post("/material/s3/" + info.id + "/parte", csrf, { number: number, checksum: checksum });
      await s3Put(signed.url, blob, checksum, onProgress);
      onProgress(blob.size);
      return;
    } catch (error) {
      onProgress(0);
      if (error.fatal || attempt >= S3_RETRIES) { throw error; }
      await s3Wait(1000 * Math.pow(2, attempt - 1));
    }
  }
}

async function s3UploadFile(form, file, row, csrf) {
  const bar = row.querySelector("progress");
  const label = row.querySelector("p");
  const mb = function (bytes) { return (bytes / 1048576).toFixed(1); };
  const info = await s3Post("/material/s3/iniciar", csrf, { name: file.name, size: file.size });
  const loaded = {};
  const show = function () {
    let done = 0;
    for (const key in loaded) { done += loaded[key]; }
    const pct = Math.min(100, Math.round((done / file.size) * 100));
    bar.value = pct;
    label.textContent = form.dataset.textoSubiendo.replace("{pct}", pct)
      .replace("{hecho}", mb(done)).replace("{total}", mb(file.size));
  };
  show();
  let next = 1;
  const lane = async function () {
    while (next <= info.parts) {
      const number = next++;
      await s3UploadPart(info, file, number, csrf, function (bytes) { loaded[number] = bytes; show(); });
    }
  };
  const lanes = [];
  const parallel = Math.max(1, parseInt(form.dataset.s3Paralelo, 10) || 3);
  for (let i = 0; i < Math.min(parallel, info.parts); i++) { lanes.push(lane()); }
  try {
    await Promise.all(lanes);
  } catch (error) {
    next = info.parts + 1;  // las demás carriles ya no toman pedazos nuevos
    s3Post("/material/s3/" + info.id + "/cancelar", csrf).catch(function () { /* la regla del bucket lo limpia */ });
    throw error;
  }
  bar.removeAttribute("value");
  label.textContent = form.dataset.textoGuardando;
  const done = await s3Post("/material/s3/" + info.id + "/completar", csrf);
  bar.value = 100;
  label.textContent = done.message || form.dataset.textoGuardando;
}

async function s3UploadAll(form) {
  const input = form.querySelector("input[type=file]");
  const files = input ? Array.prototype.slice.call(input.files) : [];
  if (!files.length) { return; }
  const csrf = form.querySelector("[name=csrf_token]").value;
  const button = form.querySelector("button[type=submit]");
  if (button) { button.disabled = true; }
  let list = form.querySelector(".subida-archivos");
  if (!list) {
    list = document.createElement("ul");
    list.className = "subida-archivos";
    list.setAttribute("role", "status");
    form.appendChild(list);
  }
  list.textContent = "";
  const rows = files.map(function (file) {
    const row = document.createElement("li");
    row.className = "subida-progreso";
    const name = document.createElement("strong");
    name.textContent = file.name;  // textContent: el nombre nunca se interpreta como HTML
    const bar = document.createElement("progress");
    bar.max = 100;
    bar.value = 0;
    const label = document.createElement("p");
    label.className = "tenue";
    label.textContent = form.dataset.textoEnEspera || "";
    row.appendChild(name); row.appendChild(bar); row.appendChild(label);
    list.appendChild(row);
    return row;
  });
  // Mientras sube, avisar antes de cerrar la página por accidente.
  const guard = function (e) { e.preventDefault(); e.returnValue = ""; };
  window.addEventListener("beforeunload", guard);
  let failed = false;
  for (let i = 0; i < files.length; i++) {
    try {
      await s3UploadFile(form, files[i], rows[i], csrf);
    } catch (error) {
      failed = true;
      rows[i].querySelector("progress").value = 0;
      rows[i].querySelector("p").textContent = error.message && error.fatal ? error.message : form.dataset.textoError;
    }
  }
  window.removeEventListener("beforeunload", guard);
  if (failed) {
    // Algo no se pudo: la lista se queda a la vista con el motivo; lo que sí llegó aparece al
    // volver a la biblioteca.
    if (button) { button.disabled = false; }
    return;
  }
  // La biblioteca muestra cómo va cada archivo (y se recarga sola cuando terminan).
  setTimeout(function () { window.location.href = "/material"; }, 1500);
}

// Biblioteca con archivos guardándose (data-esperando-subidas) o perfil con páginas por leer
// (data-esperando-fuentes, Paso 52): pregunta cada 4 s y recarga cuando terminan, salvo que la
// artista esté escribiendo en un campo.
(function () {
  const url = document.querySelector("[data-esperando-subidas]") ? "/material/s3/estado" :
    document.querySelector("[data-esperando-fuentes]") ? "/fuentes/estado" : null;
  if (!url || !window.fetch) { return; }
  const check = function () {
    fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        const typing = document.activeElement && /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) &&
          document.activeElement.type !== "file";
        if (!data.waiting && !typing) { window.location.reload(); } else { setTimeout(check, 4000); }
      })
      .catch(function () { setTimeout(check, 10000); });
  };
  setTimeout(check, 4000);
})();

// Antes y después (data-comparar, Paso 39): el deslizador muestra más o menos del original.
// Sin JavaScript la comparación se queda en mitad y mitad.
document.addEventListener("input", function (event) {
  const slider = event.target.closest("[data-comparar]");
  if (!slider) { return; }
  const figure = slider.closest(".comparar");
  if (figure) { figure.style.setProperty("--corte", slider.value + "%"); }
});
