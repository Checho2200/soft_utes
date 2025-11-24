'use strict';

console.log('💾 recepcion_form.js v2025-11-19-area cargado');

// Estado global
let currentTab = 'documento';
let establecimientoSeleccionado = null;
let areaSeleccionada = null;
let equipoSeleccionado = null;
let activeEquipoRowId = null; // fila activa del repeater
let jefeSeleccionado = null;
let personalSeleccionado = null;
let incidenciasCatalogo = [];
let validacionTimer = null;
let tipoEquipoSeleccionadoId = null;
window.tipoEquipoSeleccionadoId = null;
window.__dni_lookup_in_progress = false;

// Dominios de correo sugeridos
const dominiosCorreo = [
  'gmail.com',
  'hotmail.com',
  'outlook.com',
  'outlook.es',
  'yahoo.com',
  'yahoo.es',
  'minsa.gob.pe',
  'gob.pe'
];

const CARGOS_JEFE = [
  'jefe de establecimiento',
];

const CARGOS_JEFE_SET = new Set(CARGOS_JEFE.map((c) => c.toLowerCase().trim()));

// Navegación entre pestañas con validación
window.nextTab = function(nextTabName) { 
  if (validarPestanaActual(currentTab)) {
    showTab(nextTabName); 
  }
};
window.prevTab = function(prevTabName) { showTab(prevTabName); };

// Función para verificar si una pestaña está completa
function pestanaEstaCompleta(tabName) {
  if (tabName === 'documento') {
    const tipoDoc = document.getElementById('idTipoDocumento')?.value;
    const numDoc = document.getElementById('codigoDocumento')?.value?.trim();
    const fechaDoc = document.getElementById('fechaDeDocumento')?.value;
    const asunto = document.getElementById('asuntoDocumento')?.value?.trim();
    return !!(tipoDoc && numDoc && fechaDoc && asunto);
  }
  
  if (tabName === 'personal') {
    const establecimiento = document.getElementById('idEstablecimiento')?.value;
    const areaProcedencia = document.getElementById('idAreaRecepcion')?.value;
    const dniJefe = document.getElementById('dni_jefe')?.value?.trim();
    const dniEnvia = document.getElementById('dni_envia')?.value?.trim();
    return !!(establecimiento && areaProcedencia && dniJefe && dniEnvia);
  }
  
  if (tabName === 'equipo') {
    const rows = document.querySelectorAll('#equiposRepeater .repeater-item');

    if (!rows.length) {
      return false;
    }

    return Array.from(rows).every(row => {
      const equipoId = row.querySelector('.equipo-id')?.value;
      const sticker = row.querySelector('.equipo-sticker')?.value?.trim();
      if (!equipoId || !sticker) return false;

      const incidencias = row.querySelectorAll('.incidencia-item .incidencia-inc');
      return Array.from(incidencias).some(inc => inc.value && inc.value.trim() !== '');
    });
  }
  
  return false;
}
window.showTab = function(tabName) {
  // Validar si se puede navegar a la pestaña solicitada
  const tabOrder = ['documento', 'personal', 'equipo', 'revision'];
  const tabLabels = {
    'documento': 'Documento',
    'personal': 'Personal', 
    'equipo': 'Equipo',
    'revision': 'Revisión'
  };
  const currentIndex = tabOrder.indexOf(currentTab);
  const targetIndex = tabOrder.indexOf(tabName);
  
  // SOLO validar si va ADELANTE (targetIndex > currentIndex)
  // Permitir navegación libre hacia atrás
  if (targetIndex > currentIndex) {
    for (let i = currentIndex; i < targetIndex; i++) {
      if (!pestanaEstaCompleta(tabOrder[i])) {
        const tabFaltante = tabLabels[tabOrder[i]];
        mostrarAlerta(`⚠️ Debe completar la pestaña "${tabFaltante}" antes de continuar`, 'warning');
        return; // No permitir el cambio
      }
    }
  }
  
  const tabContents = document.querySelectorAll('.tab-content');
  const tabLinks = document.querySelectorAll('.tab-link');
  tabContents.forEach(content => content.classList.remove('active'));
  tabLinks.forEach(link => {
    link.classList.remove('active');
    // Marcar pestañas completadas
    const tab = link.getAttribute('data-tab');
      if (tab && pestanaEstaCompleta(tab)) {
        link.classList.add('completed');
        link.setAttribute('title', '✓ Completado - Click para revisar');
      } else {
        link.classList.remove('completed');
        if (tab === 'documento') {
          link.setAttribute('title', 'Complete tipo, número, fecha y asunto del documento');
        } else if (tab === 'personal') {
          link.setAttribute('title', 'Seleccione establecimiento, área, jefe y personal que envía');
        } else if (tab === 'equipo') {
          link.setAttribute('title', 'Agregue al menos un equipo con sus incidencias');
        } else if (tab === 'revision') {
          link.setAttribute('title', 'Revise todos los datos antes de enviar');
        }
    }
  });
  const targetTab = document.getElementById(`tab-${tabName}`);
  const targetLink = document.querySelector(`[data-tab="${tabName}"]`);
  if (targetTab) targetTab.classList.add('active');
  if (targetLink) targetLink.classList.add('active');
  currentTab = tabName;
  if (tabName === 'revision') actualizarResumen();
};

// Validar pestaña actual antes de avanzar
function validarPestanaActual(tabName) {
  const errores = [];
  
  if (tabName === 'documento') {
    const tipoDoc = document.getElementById('idTipoDocumento')?.value;
    const numDoc = document.getElementById('codigoDocumento')?.value?.trim();
    const fechaDoc = document.getElementById('fechaDeDocumento')?.value;
    const asunto = document.getElementById('asuntoDocumento')?.value?.trim();
    const hoy = new Date().toISOString().split('T')[0];
    
    if (!tipoDoc) errores.push('Debe seleccionar un tipo de documento');
    if (!numDoc) errores.push('Debe ingresar el número de documento');
    if (!fechaDoc) errores.push('Debe seleccionar la fecha del documento');
    else if (fechaDoc > hoy) errores.push('La fecha del documento no puede ser futura');
    if (!asunto) errores.push('Debe ingresar el asunto del documento');
  }
  
  if (tabName === 'personal') {
    const establecimiento = document.getElementById('idEstablecimiento')?.value;
    const areaProcedencia = document.getElementById('idAreaRecepcion')?.value?.trim();
    const dniJefe = document.getElementById('dni_jefe')?.value?.trim();
    const dniEnvia = document.getElementById('dni_envia')?.value?.trim();
    
    if (!establecimiento) errores.push('Debe seleccionar un establecimiento');
    if (!areaProcedencia) errores.push('Debe seleccionar un área');
    if (!dniJefe || dniJefe.length !== 8) errores.push('Debe seleccionar el Jefe que autoriza');
    if (!dniEnvia || dniEnvia.length !== 8) errores.push('Debe seleccionar el personal que envía');
  }
  
  if (tabName === 'equipo') {
    const rows = document.querySelectorAll('#equiposRepeater .repeater-item');
    if (!rows.length) {
      errores.push('Debe agregar al menos un equipo');
    } else {
      rows.forEach((row, idx) => {
        const eqId = row.querySelector('.equipo-id')?.value;
        if (!eqId) errores.push(`Equipo ${idx + 1}: debe seleccionar un equipo`);
        const stickerVal = row.querySelector('.equipo-sticker')?.value?.trim();
        if (!stickerVal) errores.push(`Equipo ${idx + 1}: ingrese el ID del sticker`);
        
        const incItems = row.querySelectorAll('.incidencia-item');
        if (!incItems.length) errores.push(`Equipo ${idx + 1}: debe tener al menos una incidencia`);
        
        incItems.forEach((incItem, incIdx) => {
          const incId = incItem.querySelector('.incidencia-inc')?.value;
          if (!incId) errores.push(`Equipo ${idx + 1}, Incidencia ${incIdx + 1}: debe seleccionar una incidencia`);
        });
      });
    }
  }
  
  if (errores.length > 0) {
    mostrarAlerta('Complete los campos requeridos:\n• ' + errores.join('\n• '), 'error');
    return false;
  }
  
  return true;
}

document.addEventListener('DOMContentLoaded', function() {
  const isEdit = !!window.__isEdit;
  const hoy = new Date().toISOString().split('T')[0];
  const fechaInput = document.getElementById('fechaDeDocumento');
  if (fechaInput) {
    fechaInput.setAttribute('max', hoy);
    if (!fechaInput.value) fechaInput.value = hoy;
  }

  incidenciasCatalogo = Array.isArray(window.__INCIDENCIAS) ? window.__INCIDENCIAS : [];
  window.__AREAS = Array.isArray(window.__AREAS) ? window.__AREAS : [];
  if (document.getElementById('idAreaRecepcion')?.value) {
    const infoAreaCard = document.getElementById('infoArea');
    if (infoAreaCard) infoAreaCard.classList.remove('hidden');
  }

  inicializarPestanas();
  inicializarBusquedaDNI();
  inicializarIncidencias();
  inicializarResumenDinamico();
  inicializarModales();

  // Submit handler con modal de confirmación
  const form = document.getElementById('formRecepcion');
  if (form) {
    form.addEventListener('submit', function(e){
      e.preventDefault(); // Siempre prevenir el submit por defecto
      
      if (!validarFormularioCompleto()) {
        return;
      }
      
      // Mostrar modal de confirmación
      const msg = isEdit ? '¿Confirma que desea actualizar esta recepción?' : '¿Confirma que desea crear esta recepción de equipo?';
      const titulo = isEdit ? 'Confirmar Actualización' : 'Confirmar Creación';
      mostrarModalConfirmacion(titulo, msg, function() {
        // Si confirma, enviar el formulario
        form.submit();
      });
    });
  }

  const initialEquipos = Array.isArray(window.__DETALLES_RECEPCION) ? window.__DETALLES_RECEPCION : [];
  inicializarEquiposRepeater(initialEquipos);

  actualizarResumen();
});

function setText(id, txt) { const el = document.getElementById(id); if (el) el.textContent = txt ?? '-'; }

function escapeHtml(text) {
  if (typeof text !== 'string') return '';
  return text.replace(/[&<>"']/g, function(ch) {
    switch (ch) {
      case '&': return '&amp;';
      case '<': return '&lt;';
      case '>': return '&gt;';
      case '"': return '&quot;';
      case '\'': return '&#039;';
      default: return ch;
    }
  });
}

function updateImageDisplay(imgElement, placeholderElement, url) {
  if (!imgElement || !placeholderElement) return;
  if (url) {
    imgElement.src = url;
    imgElement.classList.remove('hidden');
    placeholderElement.classList.add('hidden');
  } else {
    imgElement.src = '';
    imgElement.classList.add('hidden');
    placeholderElement.classList.remove('hidden');
  }
}

// SISTEMA DE PESTAÑAS
function inicializarPestanas() {
  const tabLinks = document.querySelectorAll('.tab-link');
  tabLinks.forEach(link => link.addEventListener('click', function(e){ 
    e.preventDefault(); 
    // Validar antes de cambiar de pestaña
    if (!validarPestanaActual(currentTab)) {
      return;
    }
    window.showTab(this.dataset.tab); 
  }));
  
  // Actualizar estados de pestañas al cambiar campos
  document.addEventListener('input', function() {
    actualizarEstadosPestanas();
  });
  
  document.addEventListener('change', function() {
    actualizarEstadosPestanas();
  });
}

// Actualizar estados visuales de las pestañas
function actualizarEstadosPestanas() {
  const tabLinks = document.querySelectorAll('.tab-link');
  tabLinks.forEach(link => {
    const tab = link.getAttribute('data-tab');
    if (tab && pestanaEstaCompleta(tab)) {
      link.classList.add('completed');
      link.setAttribute('title', '✓ Completado - Click para revisar');
    } else {
      link.classList.remove('completed');
    }
  });
}

// Búsqueda DNI (no usada actualmente si no hay campos)
function inicializarBusquedaDNI() {
  const btnBuscarDni = document.getElementById('btnBuscarDni');
  const dniInput = document.getElementById('dni');
  if (!btnBuscarDni || !dniInput) return;
  // Implementación opcional según APIs del proyecto.
}

// Incidencias: precarga y modo edición
function inicializarIncidencias() {
  const categoriaSelect = document.getElementById('categoria');
  const incidenciaSelect = document.getElementById('idIncidencia');
  if (!categoriaSelect || !incidenciaSelect) return;

  categoriaSelect.addEventListener('change', function() {
    poblarIncidenciasEnSelect(incidenciaSelect, this.value);
    actualizarVistaPrevia();
  });

  incidenciaSelect.addEventListener('change', function() {
    actualizarVistaPrevia();
  });

  if (window.__INCIDENCIA_EDIT) {
    const catId = window.__INCIDENCIA_EDIT.idCategoria;
    const incId = window.__INCIDENCIA_EDIT.idIncidencia;
    if (catId) {
      categoriaSelect.value = String(catId);
      poblarIncidenciasEnSelect(incidenciaSelect, catId, incId);
    }
  }
}

function poblarIncidenciasEnSelect(selectEl, categoriaId, seleccion = null) {
  if (!selectEl) return;
  const placeholder = categoriaId ? 'Seleccione la incidencia...' : 'Primero seleccione una categoría...';
  selectEl.innerHTML = `<option value="">${placeholder}</option>`;
  
  const hintEl = document.getElementById('incidenciaHint');
  if (!categoriaId) {
    if (hintEl) hintEl.textContent = 'Seleccione la categoría para ver las opciones disponibles';
    return;
  }

  const filtradas = incidenciasCatalogo.filter(inc => String(inc.categoria) === String(categoriaId));
  if (filtradas.length === 0) {
    const sinDatos = document.createElement('option');
    sinDatos.value = '';
    sinDatos.textContent = 'No hay incidencias para esta categoría';
    sinDatos.disabled = true;
    selectEl.appendChild(sinDatos);
    if (hintEl) hintEl.textContent = 'No hay incidencias registradas para esta categoría';
    return;
  }

  if (hintEl) hintEl.textContent = `${filtradas.length} incidencia${filtradas.length > 1 ? 's' : ''} disponible${filtradas.length > 1 ? 's' : ''}`;

  filtradas.forEach(inc => {
    const opt = document.createElement('option');
    opt.value = inc.id;
    opt.textContent = inc.descripcion;
    selectEl.appendChild(opt);
  });

  if (seleccion) {
    selectEl.value = String(seleccion);
  }
}

function actualizarVistaPrevia() {
  const categoriaSelect = document.getElementById('categoria');
  const incidenciaSelect = document.getElementById('idIncidencia');
  const preview = document.getElementById('incidenciaPreview');
  
  if (!preview || !categoriaSelect || !incidenciaSelect) return;
  
  const categoriaId = categoriaSelect.value;
  const incidenciaId = incidenciaSelect.value;
  
  if (!categoriaId || !incidenciaId) {
    preview.style.display = 'none';
    return;
  }
  
  const categoriaNombre = categoriaSelect.options[categoriaSelect.selectedIndex].text;
  const incidenciaNombre = incidenciaSelect.options[incidenciaSelect.selectedIndex].text;
  
  const previewCategory = preview.querySelector('.preview-category');
  const previewDescription = preview.querySelector('.preview-description');
  
  if (previewCategory) previewCategory.textContent = `📁 ${categoriaNombre}`;
  if (previewDescription) previewDescription.textContent = incidenciaNombre;
  
  preview.style.display = 'block';
}

// RESUMEN DINÁMICO
function inicializarResumenDinamico() {
  const campos = [
    'idTipoDocumento', 'codigoDocumento', 'fechaDeDocumento', 'asuntoDocumento',
    'idEstablecimiento', 'idAreaRecepcion', 'dni_jefe', 'dni_envia',
    'WhatsApp', 'correoEmergencia', 'idEquipoInformatico'
  ];
  campos.forEach(id => { 
    const el = document.getElementById(id); 
    if (el) el.addEventListener('change', actualizarResumen); 
  });
}

function actualizarResumen() {
  // ===== DOCUMENTO =====
  const tipoDocSelect = document.getElementById('idTipoDocumento');
  setText('resumen-tipoDoc', tipoDocSelect?.options[tipoDocSelect.selectedIndex]?.text || '-');
  setText('resumen-numDoc', document.getElementById('codigoDocumento')?.value || '-');
  const fecha = document.getElementById('fechaDeDocumento')?.value;
  setText('resumen-fechaDoc', fecha ? new Date(fecha).toLocaleDateString('es-PE') : '-');
  setText('resumen-asunto', document.getElementById('asuntoDocumento')?.value || '-');

  // ===== ESTABLECIMIENTO =====
  const establecimientoNombre = document.getElementById('establecimientoSeleccionado')?.value || '-';
  setText('resumen-establecimiento', establecimientoNombre);
  
  // Buscar microred del establecimiento seleccionado
  const idEstSeleccionado = document.getElementById('idEstablecimiento')?.value;
  let microredNombre = '-';
  if (idEstSeleccionado && window.__ESTABLECIMIENTOS) {
    const estObj = window.__ESTABLECIMIENTOS.find(e => e.id == idEstSeleccionado);
    if (estObj && estObj.microred) {
      microredNombre = estObj.microred;
    }
  }
  setText('resumen-microred', microredNombre);

  // ===== ÁREA =====
  const areaId = document.getElementById('idAreaRecepcion')?.value;
  let areaNombre = document.getElementById('areaSeleccionada')?.value || '-';
  if (areaId && window.__AREAS) {
    const areaObj = window.__AREAS.find(a => String(a.id) === String(areaId));
    if (areaObj) areaNombre = areaObj.nombre || areaNombre;
  }
  setText('resumen-area', areaNombre);

  // ===== JEFE QUE AUTORIZA =====
  const dniJefe = document.getElementById('dni_jefe')?.value || '';
  let jefeData = null;
  if (dniJefe && window.__PERSONAL) {
    // Siempre buscar en __PERSONAL actualizado
    jefeData = window.__PERSONAL.find(p => p.dni === dniJefe && p.estado === 'ACTIVO');
  }
  if (jefeData) {
    setText('resumen-jefe-nombre', `${jefeData.apellidoPaterno} ${jefeData.apellidoMaterno}, ${jefeData.nombres}`);
    setText('resumen-jefe-dni', jefeData.dni);
    setText('resumen-jefe-cargo', jefeData.cargo || '-');
    setText('resumen-jefe-area', jefeData.area || '-');
  } else {
    setText('resumen-jefe-nombre', '-');
    setText('resumen-jefe-dni', '-');
    setText('resumen-jefe-cargo', '-');
    setText('resumen-jefe-area', '-');
  }

  // ===== PERSONAL QUE ENVÍA =====
  const dniEnvia = document.getElementById('dni_envia')?.value || '';
  let enviaData = null;
  if (dniEnvia && window.__PERSONAL) {
    enviaData = window.__PERSONAL.find(p => p.dni === dniEnvia && p.estado === 'ACTIVO');
  }
  if (enviaData) {
    setText('resumen-envia-nombre', `${enviaData.apellidoPaterno} ${enviaData.apellidoMaterno}, ${enviaData.nombres}`);
    setText('resumen-envia-dni', enviaData.dni);
    setText('resumen-envia-cargo', enviaData.cargo || '-');
    setText('resumen-envia-area', enviaData.area || '-');
  } else {
    setText('resumen-envia-nombre', '-');
    setText('resumen-envia-dni', '-');
    setText('resumen-envia-cargo', '-');
    setText('resumen-envia-area', '-');
  }

  // ===== EQUIPOS E INCIDENCIAS =====
  const equiposDetalles = [];
  let totalEquipos = 0;
  let totalIncidencias = 0;

  const repeater = document.getElementById('equiposRepeater');
  const equiposRows = repeater ? repeater.querySelectorAll('.repeater-item') : [];
  totalEquipos = equiposRows.length;

  equiposRows.forEach((row, idx) => {
    const equipoNombre = (row.querySelector('.equipo-seleccionado')?.value || `Equipo ${idx + 1}`).trim();
    const incItems = row.querySelectorAll('.incidencia-item');
    const incidencias = [];

    incItems.forEach((incItem, incIdx) => {
      const incHidden = incItem.querySelector('.incidencia-inc');
      const incTexto = incItem.querySelector('.incidencia-texto')?.value?.trim();
      if (incHidden && incHidden.value) {
        const descripcion = incHidden.dataset?.descripcion || incTexto || `Incidencia ${incIdx + 1}`;
        incidencias.push(descripcion);
        totalIncidencias += 1;
      }
    });

    const imagen = row.querySelector('.equipo-imagen-url')?.value || '';
    const sticker = (row.querySelector('.equipo-sticker')?.value || '').trim();
    equiposDetalles.push({
      nombre: equipoNombre,
      incidencias,
      imagen,
      sticker
    });
  });

  setText('resumen-total-equipos', totalEquipos > 0 ? totalEquipos : '-');
  setText('resumen-total-incidencias', totalIncidencias > 0 ? totalIncidencias : '-');

  const detalleDiv = document.getElementById('resumen-equipos-detalle');
  renderResumenEquipos(detalleDiv, equiposDetalles);

  // ===== CONTACTO =====
  setText('resumen-whatsapp', document.getElementById('WhatsApp')?.value || '-');
  setText('resumen-email', document.getElementById('correoEmergencia')?.value || '-');
}

function renderResumenEquipos(container, equiposDetalles) {
  if (!container) return;
  if (!equiposDetalles || equiposDetalles.length === 0) {
    container.innerHTML = '<p class="resumen-equipos__empty">No hay equipos agregados</p>';
    return;
  }

  let html = '<div class="resumen-equipos">';
  equiposDetalles.forEach(eq => {
    const nombre = escapeHtml(eq.nombre || 'Equipo');
    const incidencias = Array.isArray(eq.incidencias) ? eq.incidencias.filter(Boolean) : [];
    const incidenciasHtml = incidencias.length
      ? `<ul class="resumen-equipo-card__incidencias">${incidencias.map(inc => `<li>${escapeHtml(inc)}</li>`).join('')}</ul>`
      : '<p class="resumen-equipo-card__no-incidencias">Sin incidencias registradas</p>';
    const imagenUrl = escapeHtml(eq.imagen || '');
    const sticker = escapeHtml(eq.sticker || '');
    const stickerHtml = sticker ? `<span class="resumen-equipo-card__sticker">Sticker ${sticker}</span>` : '';
    const media = imagenUrl
      ? `<img src="${imagenUrl}" alt="Imagen del equipo ${nombre}" loading="lazy" width="84" height="84">`
      : '<span class="resumen-equipo-card__placeholder">Sin imagen</span>';

    html += `
      <article class="resumen-equipo-card">
        <div class="resumen-equipo-card__media">${media}</div>
        <div class="resumen-equipo-card__body">
          <div class="resumen-equipo-card__header">
            <h6 class="resumen-equipo-card__title">${nombre}</h6>
            ${stickerHtml}
          </div>
          ${incidenciasHtml}
        </div>
      </article>`;
  });
  html += '</div>';
  container.innerHTML = html;
}

function obtenerIdsEquiposSeleccionados(excludeRowId = null) {
  const repeater = document.getElementById('equiposRepeater');
  if (!repeater) return [];
  return Array.from(repeater.querySelectorAll('.repeater-item'))
    .filter(row => !excludeRowId || row.id !== excludeRowId)
    .map(row => row.querySelector('.equipo-id')?.value)
    .filter(Boolean)
    .map(val => val.toString());
}

// ALERTAS
function mostrarAlerta(mensaje, tipo = 'info') {
  document.querySelectorAll('.alert').forEach(a => a.remove());
  const alerta = document.createElement('div');
  alerta.className = `alert alert-${tipo}`;
  alerta.textContent = mensaje;
  document.body.appendChild(alerta);
  setTimeout(() => { try { alerta.remove(); } catch(_) {} }, 5000);
}

function normalizarCargo(cargo) {
  return (cargo || '').toLowerCase().trim();
}

function esCargoJefe(cargo) {
  return CARGOS_JEFE_SET.has(normalizarCargo(cargo));
}

function mostrarLoaderModalLista(listaId, mensaje = 'Cargando...') {
  const lista = document.getElementById(listaId);
  if (lista) {
    lista.innerHTML = `
      <div class="modal-list-empty">
        <div style="animation: spin 1s linear infinite; display: inline-block;">⏳</div>
        <p>${mensaje}</p>
      </div>
    `;
  }
}

async function obtenerPersonalLista(tipo) {
  if (tipo === 'receptores') {
    return [];
  }
  const endpoints = {
    general: '/api/personal/',
    jefes: '/api/personal-jefes/',
  };
  const fallbackMap = {
    general: window.__PERSONAL || [],
    jefes: window.__PERSONAL_JEFES || window.__PERSONAL || [],
  };
  const fallback = fallbackMap[tipo] || [];
  const endpoint = endpoints[tipo];
  if (!endpoint) {
    return fallback;
  }
  const marca = Date.now();
  try {
    const response = await fetch(`${endpoint}?_=${marca}`, {
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        'Cache-Control': 'no-cache',
        'Pragma': 'no-cache',
      },
      credentials: 'same-origin',
      cache: 'no-store',
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const payload = await response.json();
    const lista = Array.isArray(payload?.results)
      ? payload.results
      : (Array.isArray(payload) ? payload : []);
    if (lista.length) {
      if (tipo === 'general') {
        window.__PERSONAL = lista;
        return lista;
      }
      if (tipo === 'jefes') {
        window.__PERSONAL_JEFES = lista;
        return lista;
      }
      return lista;
    }
    return fallback;
  } catch (error) {
    console.error('Error al obtener personal actualizado', error);
    if (!fallback.length) {
      mostrarAlerta('No se pudo cargar personal actualizado. Intente nuevamente.', 'error');
    }
    return fallback;
  }
}

// MODALES - wiring general
function inicializarModales() {
  const btnEst = document.getElementById('btnBuscarEstablecimiento');
  if (btnEst) btnEst.addEventListener('click', abrirModalEstablecimiento);
  const btnCrearEst = document.getElementById('btnCrearEstablecimiento');
  if (btnCrearEst) btnCrearEst.addEventListener('click', abrirModalCrearEstablecimiento);
  
  const btnJ = document.getElementById('btnBuscarJefe');
  if (btnJ) btnJ.addEventListener('click', abrirModalJefe);
  const btnCrearJefe = document.getElementById('btnCrearJefe');
  if (btnCrearJefe) btnCrearJefe.addEventListener('click', () => abrirModalCrearPersonal('jefe'));
  
  // Botón de Editar Personal General (sin filtros)
  const btnEditarPersonalGeneral = document.getElementById('btnEditarPersonalGeneral');
  if (btnEditarPersonalGeneral) {
    btnEditarPersonalGeneral.addEventListener('click', () => {
      // Usar el personal ya cargado en la página (window.__PERSONAL)
      const todosPersonal = window.__PERSONAL || [];
      
      if (todosPersonal.length === 0) {
        mostrarAlerta('No hay personal registrado en el sistema', 'warning');
        return;
      }
      
      // El personal ya viene mapeado del template, solo filtrar activos si es necesario
      const personalActivo = todosPersonal.filter(p => p.estado === 'ACTIVO' || !p.estado);
      
      if (personalActivo.length === 0) {
        mostrarAlerta('No hay personal activo para editar', 'warning');
        return;
      }
      
      // Abrir modal de edición general
      abrirModalBuscarPersonalGeneral(personalActivo);
    });
  }
  
  const btnPers = document.getElementById('btnBuscarPersonal');
  if (btnPers) btnPers.addEventListener('click', abrirModalPersonal);
  const btnCrearPers = document.getElementById('btnCrearPersonalEnvia');
  if (btnCrearPers) btnCrearPers.addEventListener('click', () => abrirModalCrearPersonal('envia'));

  const btnArea = document.getElementById('btnBuscarArea');
  if (btnArea) btnArea.addEventListener('click', abrirModalArea);
  const btnCrearArea = document.getElementById('btnCrearArea');
  if (btnCrearArea) btnCrearArea.addEventListener('click', abrirModalCrearArea);
  
  const btnVerPersonal = document.getElementById('btnVerPersonal');
  if (btnVerPersonal) btnVerPersonal.addEventListener('click', abrirModalPersonal);
  const btnBuscarEquipo = document.getElementById('btnBuscarEquipo');
  if (btnBuscarEquipo) btnBuscarEquipo.addEventListener('click', () => { activeEquipoRowId = null; abrirModalEquipo(); });
  const map = [
    ['buscarEstablecimiento', filtrarEstablecimientos],
    ['buscarArea', filtrarAreas],
    ['buscarJefe', filtrarJefes],
    ['buscarPersonal', filtrarPersonal],
    ['buscarEquipo', filtrarEquipos],
  ];
  map.forEach(([id, fn]) => { const el = document.getElementById(id); if (el) el.addEventListener('input', function(){ fn(this.value); }); });
  window.addEventListener('click', function(event){ if (event.target.classList?.contains('modal')) {
    if (event.target.id === 'modalEstablecimiento') cerrarModalEstablecimiento();
    if (event.target.id === 'modalJefe') cerrarModalJefe();
    if (event.target.id === 'modalPersonal') cerrarModalPersonal();
    if (event.target.id === 'modalReceptor') cerrarModalReceptor();
    if (event.target.id === 'modalEquipo') cerrarModalEquipo();
    if (event.target.id === 'modalCrearEstablecimiento') cerrarModalCrearEstablecimiento();
    if (event.target.id === 'modalCrearPersonal') cerrarModalCrearPersonal();
  }});
}

// ESTABLECIMIENTO
window.abrirModalEstablecimiento = function abrirModalEstablecimiento() {
  try {
    cargarListaEstablecimientos(window.__ESTABLECIMIENTOS || []);
    document.getElementById('modalEstablecimiento').style.display = 'block';
    document.getElementById('buscarEstablecimiento')?.focus();
  } catch (e) { console.error(e); mostrarAlerta('Error al cargar establecimientos', 'error'); }
};

function cargarListaEstablecimientos(establecimientos) {
  const lista = document.getElementById('listaEstablecimientos');
  if (!lista) return;
  lista.innerHTML = '';
  (establecimientos || []).forEach(est => {
    const item = document.createElement('div');
    item.className = 'modal-item';
    item.dataset.id = est.id;
    item.innerHTML = `
      <div class="modal-item-title">${est.nombre}</div>
      <div class="modal-item-details">
        <span>Microred: ${est.microred ?? 'N/A'}</span>
      </div>`;
    item.addEventListener('click', function(){
      document.querySelectorAll('#listaEstablecimientos .modal-item').forEach(i => i.classList.remove('selected'));
      this.classList.add('selected');
      establecimientoSeleccionado = { id: est.id, nombre: est.nombre, microred: est.microred, estado: est.estado };
      const btn = document.getElementById('btnSeleccionarEstablecimiento'); if (btn) btn.disabled = false;
    });
    lista.appendChild(item);
  });
}

function filtrarEstablecimientos(termino) {
  const items = document.querySelectorAll('#listaEstablecimientos .modal-item');
  items.forEach(item => { item.style.display = item.textContent.toLowerCase().includes((termino||'').toLowerCase()) ? 'block' : 'none'; });
}

window.seleccionarEstablecimiento = function seleccionarEstablecimiento() {
  if (!establecimientoSeleccionado) return;
  const est = establecimientoSeleccionado;
  const nom = document.getElementById('establecimientoSeleccionado'); if (nom) nom.value = est.nombre;
  const hid = document.getElementById('idEstablecimiento'); if (hid) hid.value = est.id;
  setText('mostrarNombreEst', est.nombre);
  setText('mostrarMicroredEst', est.microred || 'N/A');
  setText('mostrarEstadoEst', est.estado || '—');
  const info = document.getElementById('infoEstablecimiento'); if (info) info.classList.remove('hidden');
  cerrarModalEstablecimiento();
  mostrarAlerta('Establecimiento seleccionado correctamente', 'success');
  actualizarResumen();
};

window.cerrarModalEstablecimiento = function cerrarModalEstablecimiento() {
  const modal = document.getElementById('modalEstablecimiento'); if (modal) modal.style.display = 'none';
  const bus = document.getElementById('buscarEstablecimiento'); if (bus) bus.value = '';
  const btn = document.getElementById('btnSeleccionarEstablecimiento'); if (btn) btn.disabled = true;
  document.querySelectorAll('#listaEstablecimientos .modal-item').forEach(i => i.classList.remove('selected'));
  establecimientoSeleccionado = null;
};

function obtenerPrefijoSticker(tipoNombre, prefijoImpl) {
  const autoFromTipo = (nombre) => {
    const tipo = (nombre || '').toLowerCase();
    if (tipo.includes('cpu') || tipo.includes('pc')) return 'ID-C';
    if (tipo.includes('impresora')) return 'ID-I';
    if (tipo.includes('monitor')) return 'ID-M';
    return 'ID-';
  };

  const helperPref = (prefijoImpl || '').trim();
  if (helperPref && helperPref !== 'ID-') {
    return helperPref;
  }

  return autoFromTipo(tipoNombre);
}

function aplicarPrefijoSticker(row, equipoData) {
  if (!row) return;
  const stickerInput = row.querySelector('.equipo-sticker');
  const prefix = obtenerPrefijoSticker(equipoData?.tipo, equipoData?.stickerPrefix);
  if (stickerInput) {
    const current = (stickerInput.value || '').trim();
    const prevPrefix = stickerInput.dataset.prefixApplied || '';
    const shouldReplace = !current || current === 'ID-' || current === prevPrefix;
    if (shouldReplace) {
      stickerInput.value = prefix;
    }
    stickerInput.placeholder = `${prefix}...`;
    stickerInput.dataset.prefixApplied = prefix;
  }
}

// ÁREA
window.abrirModalArea = function abrirModalArea() {
  try {
    cargarListaAreas(window.__AREAS || []);
    document.getElementById('modalArea').style.display = 'block';
    document.getElementById('buscarArea')?.focus();
  } catch (e) { console.error(e); mostrarAlerta('Error al cargar áreas', 'error'); }
};

function cargarListaAreas(areas) {
  const lista = document.getElementById('listaAreas');
  if (!lista) return;
  lista.innerHTML = '';
  (areas || []).forEach(area => {
    const item = document.createElement('div');
    item.className = 'modal-item';
    item.dataset.id = area.id;
    item.innerHTML = `
      <div class="modal-item-title">${area.nombre}</div>
      <div class="modal-item-details"></div>`;
    item.addEventListener('click', function() {
      document.querySelectorAll('#listaAreas .modal-item').forEach(i => i.classList.remove('selected'));
      this.classList.add('selected');
      areaSeleccionada = { id: area.id, nombre: area.nombre };
      const btn = document.getElementById('btnSeleccionarArea'); if (btn) btn.disabled = false;
    });
    lista.appendChild(item);
  });
}

function filtrarAreas(termino) {
  const items = document.querySelectorAll('#listaAreas .modal-item');
  items.forEach(item => { item.style.display = item.textContent.toLowerCase().includes((termino||'').toLowerCase()) ? 'block' : 'none'; });
}

window.seleccionarArea = function seleccionarArea() {
  if (!areaSeleccionada) return;
  const area = areaSeleccionada;
  const nombreInput = document.getElementById('areaSeleccionada'); if (nombreInput) nombreInput.value = area.nombre;
  const hidden = document.getElementById('idAreaRecepcion'); if (hidden) hidden.value = area.id;
  const info = document.getElementById('infoArea'); if (info) info.classList.remove('hidden');
  setText('mostrarAreaNombre', area.nombre);
  cerrarModalArea();
  mostrarAlerta('Área seleccionada correctamente', 'success');
  actualizarResumen();
};

window.cerrarModalArea = function cerrarModalArea() {
  const modal = document.getElementById('modalArea'); if (modal) modal.style.display = 'none';
  const bus = document.getElementById('buscarArea'); if (bus) bus.value = '';
  const btn = document.getElementById('btnSeleccionarArea'); if (btn) btn.disabled = true;
  document.querySelectorAll('#listaAreas .modal-item').forEach(i => i.classList.remove('selected'));
  areaSeleccionada = null;
};

window.abrirModalCrearArea = function abrirModalCrearArea() {
  document.getElementById('nombreNuevaArea').value = '';
  document.getElementById('feedbackCrearArea').textContent = '';
  document.getElementById('modalCrearArea').style.display = 'block';
  document.getElementById('nombreNuevaArea').focus();
};

window.cerrarModalCrearArea = function cerrarModalCrearArea() {
  document.getElementById('modalCrearArea').style.display = 'none';
};

window.crearAreaDesdeModal = async function crearAreaDesdeModal() {
  const nombre = document.getElementById('nombreNuevaArea').value.trim();
  const feedback = document.getElementById('feedbackCrearArea');
  if (feedback) {
    feedback.textContent = '';
    feedback.className = 'field-hint';
  }
  if (!nombre) {
    if (feedback) {
      feedback.textContent = '❌ Ingrese un nombre válido';
      feedback.className = 'field-hint is-error';
    }
    return;
  }
  const existe = (window.__AREAS || []).some(a => (a.nombre || '').toLowerCase() === nombre.toLowerCase());
  if (existe) {
    if (feedback) {
      feedback.textContent = '❌ Ya existe un área con ese nombre';
      feedback.className = 'field-hint is-error';
    }
    return;
  }
  try {
    const csrf = document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    const resp = await fetch('/areas/crear/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-CSRFToken': csrf,
        'X-Requested-With': 'XMLHttpRequest'
      },
      body: new URLSearchParams({ nombre })
    });
    const data = await resp.json();
    if (!resp.ok || data.error) {
      throw new Error(data.error || 'No se pudo crear el área');
    }
    // Actualizar catálogo local
    if (!window.__AREAS) window.__AREAS = [];
    window.__AREAS.push({ id: data.id, nombre: data.nombre, estado: data.estado || 'ACTIVO' });
    cargarListaAreas(window.__AREAS);
    // Seleccionar automáticamente
    areaSeleccionada = { id: data.id, nombre: data.nombre };
    seleccionarArea();
    cerrarModalCrearArea();
    mostrarToast('Área creada correctamente', 'success');
  } catch (error) {
    console.error(error);
    if (feedback) {
      feedback.textContent = error.message || 'Error al crear el área';
      feedback.className = 'field-hint is-error';
    }
  }
};

// EQUIPO
window.abrirModalEquipo = function abrirModalEquipo() {
  try {
    // Filtrar equipos según el tipo informático seleccionado en el tab actual
    const idTipoEquipo = document.getElementById('idTipoEquipo')?.value;
    let equiposFiltrados = window.__EQUIPOS || [];
    
    if (idTipoEquipo) {
      equiposFiltrados = equiposFiltrados.filter(eq => {
        return eq.idTipoEquipo == idTipoEquipo || eq.tipo_id == idTipoEquipo;
      });
    }

    const seleccionados = obtenerIdsEquiposSeleccionados(activeEquipoRowId);
    if (seleccionados.length) {
      equiposFiltrados = equiposFiltrados.filter(eq => !seleccionados.includes(eq.id?.toString()));
    }
    
    cargarListaEquipos(equiposFiltrados);
    document.getElementById('modalEquipo').style.display = 'block';
    document.getElementById('buscarEquipo')?.focus();
  } catch (e) { console.error(e); mostrarAlerta('Error al cargar equipos', 'error'); }
};

function cargarListaEquipos(equipos) {
  const lista = document.getElementById('listaEquipos'); if (!lista) return;
  lista.innerHTML = '';
  if (!equipos || !equipos.length) {
    lista.innerHTML = `
      <div class="modal-list-empty">
        <span>Todos los equipos disponibles ya fueron seleccionados en esta recepción.</span>
      </div>`;
    return;
  }
  (equipos || []).forEach(eq => {
    const item = document.createElement('div');
    const nombre = escapeHtml(eq.nombre || 'Equipo');
    const tipo = escapeHtml(eq.tipo || '—');
    const marca = escapeHtml(eq.marca || '—');
    const modelo = escapeHtml(eq.modelo || '—');
    const serie = escapeHtml(eq.serie || '—');
    const patrimonio = escapeHtml(eq.patrimonio || '—');
    const estado = escapeHtml(eq.estado || '—');
    const imagenUrl = escapeHtml(eq.imagen || '');
    item.className = 'modal-item modal-item--with-thumb';
    item.dataset.id = eq.id;
    const thumb = imagenUrl
      ? `<img src="${imagenUrl}" alt="Modelo ${nombre}" loading="lazy" width="72" height="72">`
      : '<span class="modal-item-thumb__placeholder">Sin imagen</span>';
    item.innerHTML = `
      <div class="modal-item-thumb">${thumb}</div>
      <div class="modal-item-body">
        <div class="modal-item-title">${nombre}</div>
        <div class="modal-item-details">
          <span>Tipo: ${tipo}</span>
          <span>Marca: ${marca}</span>
          <span>Modelo: ${modelo}</span>
          <span>Serie: ${serie}</span>
          <span>Patrimonio: ${patrimonio}</span>
          <span>Estado: ${estado}</span>
        </div>
      </div>`;
    item.addEventListener('click', function(){
      document.querySelectorAll('#listaEquipos .modal-item').forEach(i => i.classList.remove('selected'));
      this.classList.add('selected');
      equipoSeleccionado = eq;
      const b = document.getElementById('btnSeleccionarEquipo'); if (b) b.disabled = false;
    });
    lista.appendChild(item);
  });
}

function filtrarEquipos(termino) {
  const items = document.querySelectorAll('#listaEquipos .modal-item');
  items.forEach(item => { item.style.display = item.textContent.toLowerCase().includes((termino||'').toLowerCase()) ? 'block' : 'none'; });
}

window.seleccionarEquipo = function seleccionarEquipo() {
  if (!equipoSeleccionado) return;
  if (!activeEquipoRowId) {
    mostrarAlerta('Seleccione primero el bloque de equipo que desea completar.', 'warning');
    cerrarModalEquipo();
    return;
  }
  const row = document.getElementById(activeEquipoRowId);
  if (row) {
    row.querySelector('.equipo-seleccionado').value = equipoSeleccionado.nombre;
    row.querySelector('.equipo-id').value = equipoSeleccionado.id;
    const tipoEquipoId = Number(equipoSeleccionado.idTipoEquipo) || null;
    if (tipoEquipoId) {
      row.dataset.tipoEquipoId = tipoEquipoId;
    } else {
      delete row.dataset.tipoEquipoId;
    }
    setRowText(row, 'det-nombre', equipoSeleccionado.nombre);
    setRowText(row, 'det-tipo', equipoSeleccionado.tipo);
    setRowText(row, 'det-modelo', `${equipoSeleccionado.marca ?? ''} ${equipoSeleccionado.modelo ?? ''}`.trim());
    setRowText(row, 'det-serie', equipoSeleccionado.serie);
    setRowText(row, 'det-patrimonio', equipoSeleccionado.patrimonio);
    setRowText(row, 'det-estado', equipoSeleccionado.estado);
    const rowImageInput = row.querySelector('.equipo-imagen-url');
    if (rowImageInput) rowImageInput.value = equipoSeleccionado.imagen || '';
    const rowImg = row.querySelector('.info-equipo-img');
    const rowPlaceholder = row.querySelector('.info-equipo-img-placeholder');
    updateImageDisplay(rowImg, rowPlaceholder, equipoSeleccionado.imagen);
    row.querySelector('.info-equipo-row')?.classList.remove('hidden');
    aplicarPrefijoSticker(row, equipoSeleccionado);
  }
  cerrarModalEquipo();
  mostrarAlerta('Equipo seleccionado correctamente', 'success');
  tipoEquipoSeleccionadoId = Number(equipoSeleccionado.idTipoEquipo) || null;
  window.tipoEquipoSeleccionadoId = tipoEquipoSeleccionadoId;
  filtrarIncidencias();
  actualizarResumen();
};

function setRowText(row, cls, txt) { const el = row.querySelector(`.${cls}`); if (el) el.textContent = txt ?? '-'; }

window.cerrarModalEquipo = function cerrarModalEquipo() {
  const modal = document.getElementById('modalEquipo'); if (modal) modal.style.display = 'none';
  const b = document.getElementById('buscarEquipo'); if (b) b.value = '';
  const sel = document.getElementById('btnSeleccionarEquipo'); if (sel) sel.disabled = true;
  document.querySelectorAll('#listaEquipos .modal-item').forEach(i => i.classList.remove('selected'));
  equipoSeleccionado = null;
};

// 🔥 CARGAR INCIDENCIAS FILTRADAS POR TIPO DE EQUIPO
function cargarIncidenciasPorTipo(idTipoEquipo) {
  if (!idTipoEquipo) {
    console.warn('⚠️ No se proporcionó idTipoEquipo, se usarán todas las incidencias');
    return;
  }
  
  console.log(`🔍 Cargando incidencias para tipo de equipo ID: ${idTipoEquipo}`);
  
  // Mostrar indicador visual de carga
  const lista = document.getElementById('listaIncidencias');
  if (lista) {
    lista.innerHTML = `
      <div class="modal-list-empty">
        <div style="animation: spin 1s linear infinite; display: inline-block;">⚙️</div>
        <p>Cargando incidencias filtradas...</p>
      </div>
    `;
  }
  
  fetch(`/api/incidencias-tipo-equipo/${idTipoEquipo}/`)
    .then(response => {
      if (!response.ok) throw new Error(`HTTP error ${response.status}`);
      return response.json();
    })
    .then(incidencias => {
      console.log(`✅ ${incidencias.length} incidencias recibidas para tipo ${idTipoEquipo}`);
      
      // Actualizar window.__INCIDENCIAS con las incidencias filtradas
      window.__INCIDENCIAS = incidencias.map(inc => ({
        id: inc.idIncidencia,
        categoria: inc.idCategoria_id,
        descripcion: inc.descripcionIncidencia
      }));
      
      console.log('✅ window.__INCIDENCIAS actualizado con incidencias filtradas por tipo');
      console.log('📋 Incidencias disponibles:', window.__INCIDENCIAS.length);
      
      // 🔄 Si el modal de incidencias está abierto, refrescarlo con las nuevas incidencias
      const modalIncidencia = document.getElementById('modalBuscarIncidencia');
      if (modalIncidencia && modalIncidencia.style.display === 'flex') {
        console.log('🔄 Refrescando modal de incidencias con las nuevas incidencias filtradas');
        if (typeof filtrarIncidencias === 'function') {
          filtrarIncidencias();
        }
      }
    })
    .catch(error => {
      console.error('❌ Error cargando incidencias por tipo:', error);
      mostrarAlerta('Error al cargar incidencias. Se mostrarán todas.', 'warning');
      
      // Restaurar lista en caso de error
      if (lista && typeof filtrarIncidencias === 'function') {
        filtrarIncidencias();
      }
    });
}

// JEFE
window.abrirModalJefe = async function abrirModalJefe() {
  try {
    mostrarLoaderModalLista('listaJefes', 'Consultando personal actualizado...');
    const jefes = await obtenerPersonalLista('jefes');
    if (!jefes.length) {
      mostrarAlerta('No hay jefes registrados.', 'warning');
    }
    cargarListaJefes(jefes);
    document.getElementById('modalJefe').style.display = 'block';
    document.getElementById('buscarJefe')?.focus();
  } catch (e) { 
    console.error(e); 
    mostrarAlerta('Error al cargar jefes', 'error'); 
  }
};

function cargarListaJefes(jefes) {
  const lista = document.getElementById('listaJefes'); if (!lista) return;
  lista.innerHTML = '';
  if (!jefes || jefes.length === 0) {
    lista.innerHTML = '<div style="text-align:center;padding:40px;color:#64748b;">No se encontraron jefes.</div>';
    return;
  }
  jefes.forEach(jefe => {
    const item = document.createElement('div');
    item.className = 'modal-item';
    item.dataset.id = jefe.id;
    item.innerHTML = `
      <div class="modal-item-title">${jefe.nombres} ${jefe.apellidoPaterno} ${jefe.apellidoMaterno}</div>
      <div class="modal-item-details">
        <span>DNI: ${jefe.dni}</span>
        <span>Cargo: ${jefe.cargo}</span>
        <span>Área: ${jefe.area}</span>
        <span>Teléfono: ${jefe.telefono}</span>
        <span>Correo: ${jefe.correo}</span>
        <span>Estado: ${jefe.estado}</span>
      </div>`;
    item.addEventListener('click', function(){
      document.querySelectorAll('#listaJefes .modal-item').forEach(i => i.classList.remove('selected'));
      this.classList.add('selected');
      jefeSeleccionado = jefe;
      const btn = document.getElementById('btnSeleccionarJefe'); if (btn) btn.disabled = false;
    });
    lista.appendChild(item);
  });
}

function filtrarJefes(termino) {
  const items = document.querySelectorAll('#listaJefes .modal-item');
  items.forEach(item => { item.style.display = item.textContent.toLowerCase().includes((termino||'').toLowerCase()) ? 'block' : 'none'; });
}

window.seleccionarJefe = function seleccionarJefe() {
  if (!jefeSeleccionado) return;
  const nom = `${jefeSeleccionado.nombres} ${jefeSeleccionado.apellidoPaterno} ${jefeSeleccionado.apellidoMaterno}`;
  const inp = document.getElementById('jefeSeleccionado'); if (inp) inp.value = nom;
  const dni = document.getElementById('dni_jefe'); if (dni) dni.value = jefeSeleccionado.dni;
  setText('mostrarNombresJefe', jefeSeleccionado.nombres);
  setText('mostrarApellidoPJefe', jefeSeleccionado.apellidoPaterno);
  setText('mostrarApellidoMJefe', jefeSeleccionado.apellidoMaterno);
  setText('mostrarDniJefe', jefeSeleccionado.dni);
  setText('mostrarCargoJefe', jefeSeleccionado.cargo);
  setText('mostrarAreaJefe', jefeSeleccionado.area);
  setText('mostrarTelefonoJefe', jefeSeleccionado.telefono || 'N/A');
  setText('mostrarCorreoJefe', jefeSeleccionado.correo || 'N/A');
  const info = document.getElementById('infoJefe'); if (info) info.classList.remove('hidden');
  cerrarModalJefe();
  mostrarAlerta('Jefe de establecimiento seleccionado correctamente', 'success');
  actualizarResumen();
};

window.cerrarModalJefe = function cerrarModalJefe() {
  const modal = document.getElementById('modalJefe'); if (modal) modal.style.display = 'none';
  const b = document.getElementById('buscarJefe'); if (b) b.value = '';
  const btn = document.getElementById('btnSeleccionarJefe'); if (btn) btn.disabled = true;
  document.querySelectorAll('#listaJefes .modal-item').forEach(i => i.classList.remove('selected'));
  jefeSeleccionado = null;
};

// PERSONAL
window.abrirModalPersonal = async function abrirModalPersonal() {
  try {
    mostrarLoaderModalLista('listaPersonal', 'Consultando personal actualizado...');
    const personalGeneral = await obtenerPersonalLista('general');
    const personalEnvia = (personalGeneral || []).filter(p => {
      if (p.estado && p.estado !== 'ACTIVO') return false;
      return !esCargoJefe(p.cargo);
    });
    if (!personalEnvia.length) {
      mostrarAlerta('No hay personal disponible para envío.', 'warning');
    }
    cargarListaPersonal(personalEnvia);
    document.getElementById('modalPersonal').style.display = 'block';
    document.getElementById('buscarPersonal')?.focus();
  } catch (e) { console.error(e); mostrarAlerta('Error al cargar personal', 'error'); }
};

function cargarListaPersonal(personal) {
  const lista = document.getElementById('listaPersonal'); if (!lista) return;
  lista.innerHTML = '';
  if (!personal || personal.length === 0) {
    lista.innerHTML = '<div style="text-align:center;padding:40px;color:#64748b;">No hay personal registrado.</div>';
    return;
  }
  personal.forEach(p => {
    const item = document.createElement('div');
    item.className = 'modal-item';
    item.innerHTML = `
      <div class="modal-item-title">${p.nombres} ${p.apellidoPaterno} ${p.apellidoMaterno}</div>
      <div class="modal-item-details">
        <span>DNI: ${p.dni}</span>
        <span>Cargo: ${p.cargo}</span>
        <span>Área: ${p.area}</span>
        <span>Teléfono: ${p.telefono ?? 'N/A'}</span>
        <span>Correo: ${p.correo ?? 'N/A'}</span>
        <span>Estado: ${p.estado ?? ''}</span>
      </div>`;
    item.addEventListener('click', function(){
      document.querySelectorAll('#listaPersonal .modal-item').forEach(i => i.classList.remove('selected'));
      this.classList.add('selected');
      personalSeleccionado = p;
      const btn = document.getElementById('btnSeleccionarPersonal'); if (btn) btn.disabled = false;
    });
    lista.appendChild(item);
  });
}

function filtrarPersonal(termino) {
  const items = document.querySelectorAll('#listaPersonal .modal-item');
  items.forEach(item => { item.style.display = item.textContent.toLowerCase().includes((termino||'').toLowerCase()) ? 'block' : 'none'; });
}

window.cerrarModalPersonal = function cerrarModalPersonal() {
  const m = document.getElementById('modalPersonal'); if (m) m.style.display = 'none';
  const b = document.getElementById('buscarPersonal'); if (b) b.value = '';
  const btn = document.getElementById('btnSeleccionarPersonal'); if (btn) btn.disabled = true;
  document.querySelectorAll('#listaPersonal .modal-item').forEach(i => i.classList.remove('selected'));
  personalSeleccionado = null;
};

window.seleccionarPersonal = function seleccionarPersonal() {
  if (!personalSeleccionado) return;
  const nom = `${personalSeleccionado.nombres} ${personalSeleccionado.apellidoPaterno} ${personalSeleccionado.apellidoMaterno}`;
  const inp = document.getElementById('empleadoSeleccionado'); if (inp) inp.value = nom;
  const dni = document.getElementById('dni_envia'); if (dni) dni.value = personalSeleccionado.dni;
  const apellidos = `${personalSeleccionado.apellidoPaterno ?? ''} ${personalSeleccionado.apellidoMaterno ?? ''}`.trim();
  setText('mostrarNombresEnvia', personalSeleccionado.nombres);
  setText('mostrarApellidosEnvia', apellidos || '-');
  setText('mostrarDniEnvia', personalSeleccionado.dni || '-');
  setText('mostrarCargoEnvia', personalSeleccionado.cargo || '-');
  setText('mostrarAreaEnvia', personalSeleccionado.area || '-');
  setText('mostrarTelefonoEnvia', personalSeleccionado.telefono || 'N/A');
  setText('mostrarCorreoEnvia', personalSeleccionado.correo || 'N/A');
  const info = document.getElementById('infoPersonalEnvia'); if (info) info.classList.remove('hidden');
  cerrarModalPersonal();
  mostrarAlerta('Personal seleccionado correctamente', 'success');
  actualizarResumen();
};

// Función para actualizar todas las listas de personal después de crear uno nuevo
function actualizarListasPersonal() {
  const modalJefe = document.getElementById('modalJefe');
  if (modalJefe && modalJefe.style.display === 'block') {
    obtenerPersonalLista('jefes').then(lista => cargarListaJefes(lista || []));
  }
  
  const modalPersonal = document.getElementById('modalPersonal');
  if (modalPersonal && modalPersonal.style.display === 'block') {
    obtenerPersonalLista('general').then(lista => {
      const personalEnvia = (lista || []).filter(p => {
        if (p.estado && p.estado !== 'ACTIVO') return false;
        return !esCargoJefe(p.cargo);
      });
      cargarListaPersonal(personalEnvia);
    });
  }
}

// REPEATER DE EQUIPOS (creación)
function inicializarEquiposRepeater(initialEquipos = []) {
  const cont = document.getElementById('equiposRepeater');
  const btnAdd = document.getElementById('btnAddEquipo');
  if (!cont || !btnAdd) return;

  const dataset = Array.isArray(initialEquipos) && initialEquipos.length ? initialEquipos : [null];
  dataset.forEach(data => agregarFilaEquipo(data));
  btnAdd.addEventListener('click', () => agregarFilaEquipo());

  function agregarFilaEquipo(prefill = null) {
    const uniqueSuffix = `${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    const rowId = `row-equipo-${uniqueSuffix}`;
    const row = document.createElement('div');
    row.className = 'repeater-item';
    row.id = rowId;
    row.innerHTML = `
      <div class="repeater-grid">
        <div class="form-group" style="grid-column: span 2;">
          <label class="form-label required">Equipo</label>
          <div class="input-group">
            <input type="text" class="form-input equipo-seleccionado" placeholder="Buscar equipo..." readonly required>
            <input type="hidden" name="equipos[${rowId}][id]" class="equipo-id">
            <input type="hidden" class="equipo-imagen-url" name="equipos[${rowId}][imagen]">
            <button type="button" class="btn-search btn-buscar-equipo-row">Buscar</button>
          </div>
        </div>
        <div class="form-group">
          <label class="form-label required">ID del sticker</label>
          <input type="text" class="form-input equipo-sticker" name="equipos[${rowId}][sticker]" placeholder="Ej. STK-00123" maxlength="50" required>
          <small class="form-hint">Código manual que irá en el sticker del equipo</small>
        </div>
      </div>
      <div class="data-card info-equipo-row hidden" style="margin-top:12px;">
        <div class="data-card-header">Equipo Seleccionado</div>
        <div class="info-equipo-wrapper">
          <div class="info-equipo-media">
            <img class="info-equipo-img hidden" alt="Imagen del equipo seleccionado" loading="lazy">
            <div class="info-equipo-img-placeholder">
              <span class="info-equipo-img-placeholder__icon">🖼️</span>
              <span class="info-equipo-img-placeholder__text">Sin imagen</span>
            </div>
          </div>
          <div class="data-card-body info-equipo-details">
            <div class="data-row"><span class="data-key">Nombre:</span><span class="data-value det-nombre">-</span></div>
            <div class="data-row"><span class="data-key">Tipo:</span><span class="data-value det-tipo">-</span></div>
            <div class="data-row"><span class="data-key">Marca/Modelo:</span><span class="data-value det-modelo">-</span></div>
            <div class="data-row"><span class="data-key">Serie:</span><span class="data-value det-serie">-</span></div>
            <div class="data-row"><span class="data-key">Patrimonio:</span><span class="data-value det-patrimonio">-</span></div>
            <div class="data-row" style="border-bottom:none;"><span class="data-key">Estado:</span><span class="data-value det-estado">-</span></div>
          </div>
        </div>
      </div>
      <div class="incidencias-container" style="margin-top:16px;">
        <div class="incidencias-header" style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <h4 style="margin:0;font-weight:700;color:var(--color-gray-800);">Incidencias del Equipo</h4>
          <button type="button" class="btn-icon btn-add-incidencia btn-add">Agregar Incidencia</button>
        </div>
        <div class="incidencias-repeater"></div>
      </div>
      <div class="repeater-actions">
        <button type="button" class="btn-icon btn-remove btn-remove-row">Quitar Equipo</button>
      </div>`;

    cont.appendChild(row);

    row.querySelector('.btn-buscar-equipo-row').addEventListener('click', () => { activeEquipoRowId = rowId; abrirModalEquipo(); });
    row.querySelector('.btn-add-incidencia').addEventListener('click', () => agregarIncidencia(rowId));
    row.querySelector('.btn-remove-row').addEventListener('click', () => { row.remove(); actualizarResumen(); });
    
    if (prefill) {
      const stickerInput = row.querySelector('.equipo-sticker');
      const nombreInput = row.querySelector('.equipo-seleccionado');
      const idInput = row.querySelector('.equipo-id');
      if (stickerInput) stickerInput.value = prefill.sticker || '';
      if (nombreInput) nombreInput.value = prefill.nombre || '';
      if (idInput) idInput.value = prefill.id || '';
      if (prefill.idTipoEquipo) {
        row.dataset.tipoEquipoId = prefill.idTipoEquipo;
      }
      setRowText(row, 'det-nombre', prefill.nombre || '-');
      setRowText(row, 'det-tipo', prefill.tipo || '-');
      setRowText(row, 'det-modelo', `${prefill.marca ?? ''} ${prefill.modelo ?? ''}`.trim());
      setRowText(row, 'det-serie', prefill.serie || '-');
      setRowText(row, 'det-patrimonio', prefill.patrimonio || '-');
      setRowText(row, 'det-estado', prefill.estado || '-');
      const rowImageInput = row.querySelector('.equipo-imagen-url');
      if (rowImageInput) rowImageInput.value = prefill.imagen || '';
      const rowImg = row.querySelector('.info-equipo-img');
      const rowPlaceholder = row.querySelector('.info-equipo-img-placeholder');
      updateImageDisplay(rowImg, rowPlaceholder, prefill.imagen);
      row.querySelector('.info-equipo-row')?.classList.remove('hidden');
      aplicarPrefijoSticker(row, prefill);

      const incidenciasPrefill = Array.isArray(prefill.incidencias) && prefill.incidencias.length
        ? prefill.incidencias
        : [];
      if (incidenciasPrefill.length) {
        incidenciasPrefill.forEach(inc => agregarIncidencia(rowId, inc));
      } else {
        agregarIncidencia(rowId);
      }
    } else {
      aplicarPrefijoSticker(row, null);
      agregarIncidencia(rowId);
    }
  }

  function agregarIncidencia(equipoRowId, incidenciaData = null) {
    const row = document.getElementById(equipoRowId);
    if (!row) return;
    
    const incContainer = row.querySelector('.incidencias-repeater');
    const incCount = incContainer.querySelectorAll('.incidencia-item').length;
    const incId = `inc-${equipoRowId}-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    
    const incItem = document.createElement('div');
    incItem.className = 'incidencia-item';
    incItem.id = incId;
    incItem.style.cssText = 'display:flex;gap:12px;margin-bottom:12px;padding:14px;background:#f9fafb;border-radius:10px;border:2px solid #e5e7eb;align-items:center;';
    incItem.innerHTML = `
      <div class="form-group" style="margin:0;flex:1;">
        <label class="form-label required" style="margin-bottom:6px;font-size:13px;font-weight:600;color:#374151;">Incidencia ${incCount + 1}</label>
        <div class="input-group">
          <input type="text" class="form-input incidencia-texto" data-inc-id="${incId}" placeholder="Haga clic para seleccionar una incidencia..." readonly required style="font-size:14px;">
          <input type="hidden" name="equipos[${equipoRowId}][incidencias][${incCount}]" class="incidencia-inc" data-inc-id="${incId}">
          <button type="button" class="btn-search btn-seleccionar-incidencia" style="padding:10px 16px;font-size:14px;">Seleccionar</button>
        </div>
      </div>
      <div style="display:flex;align-items:end;">
        <button type="button" class="btn-icon btn-remove btn-remove-incidencia" style="height:44px;min-width:44px;padding:0 12px;">
          <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/>
          </svg>
        </button>
      </div>`;
    
    incContainer.appendChild(incItem);

    if (incidenciaData) {
      const hidden = incItem.querySelector('.incidencia-inc');
      const texto = incItem.querySelector('.incidencia-texto');
      if (hidden) {
        hidden.value = incidenciaData.id || '';
        hidden.dataset.descripcion = incidenciaData.descripcion || '';
      }
      if (texto) texto.value = incidenciaData.descripcion || '';
    }
    
    // Event listener para abrir el modal de selección de incidencia
    const btnSeleccionar = incItem.querySelector('.btn-seleccionar-incidencia');
    btnSeleccionar.addEventListener('click', () => {
      abrirModalIncidenciaRepeater(equipoRowId, incId);
    });
    
    incItem.querySelector('.btn-remove-incidencia').addEventListener('click', () => {
      if (incContainer.querySelectorAll('.incidencia-item').length > 1) {
        incItem.remove();
        // Renumerar las incidencias restantes
        incContainer.querySelectorAll('.incidencia-item').forEach((item, idx) => {
          const label = item.querySelector('label');
          if (label) label.textContent = `Incidencia ${idx + 1}`;
        });
        actualizarResumen();
      } else {
        mostrarAlerta('Cada equipo debe tener al menos una incidencia', 'warning');
      }
    });
  }
}

// VALIDACIÓN
function validarFormularioCompleto() {
  const errores = [];
  const tipoDoc = document.getElementById('idTipoDocumento')?.value;
  const numDoc = document.getElementById('codigoDocumento')?.value?.trim();
  const fechaDoc = document.getElementById('fechaDeDocumento')?.value;
  const asunto = document.getElementById('asuntoDocumento')?.value?.trim();
  const hoy = new Date().toISOString().split('T')[0];
  if (!tipoDoc) errores.push('Debe seleccionar un tipo de documento');
  if (!numDoc) errores.push('Debe ingresar el número de documento');
  if (!fechaDoc) errores.push('Debe seleccionar la fecha del documento');
  else if (fechaDoc > hoy) errores.push('La fecha del documento no puede ser futura');
  if (!asunto) errores.push('Debe ingresar el asunto del documento');

  const establecimiento = document.getElementById('idEstablecimiento')?.value;
  const areaProcedencia = document.getElementById('idAreaRecepcion')?.value;
  const dniJefe = document.getElementById('dni_jefe')?.value?.trim();
  const dniEnvia = document.getElementById('dni_envia')?.value?.trim();
  if (!establecimiento) errores.push('Debe seleccionar un establecimiento');
  if (!areaProcedencia) errores.push('Debe seleccionar un área');
  if (!dniJefe || dniJefe.length !== 8) errores.push('Debe seleccionar el Jefe que autoriza');
  if (!dniEnvia || dniEnvia.length !== 8) errores.push('Debe seleccionar el empleado que envía');

  // Validar stickers únicos en el formulario
  const stickersSet = new Set();
  document.querySelectorAll('#equiposRepeater .repeater-item').forEach((row, idx) => {
    const stickerVal = row.querySelector('.equipo-sticker')?.value?.trim();
    if (stickerVal) {
      if (stickersSet.has(stickerVal)) {
        errores.push(`El ID de sticker "${stickerVal}" está repetido (revisión en equipo ${idx + 1}). Debe ser único.`);
      } else {
        stickersSet.add(stickerVal);
      }
    }
  });

  const rows = document.querySelectorAll('#equiposRepeater .repeater-item');
  if (rows.length === 0) errores.push('Debe agregar al menos un equipo');
  rows.forEach((row, idx) => {
    const eqId = row.querySelector('.equipo-id')?.value;
    if (!eqId) errores.push(`Equipo ${idx + 1}: seleccione un equipo`);
    const stickerVal = row.querySelector('.equipo-sticker')?.value?.trim();
    if (!stickerVal) errores.push(`Equipo ${idx + 1}: ingrese el ID del sticker`);
    
    const incItems = row.querySelectorAll('.incidencia-item');
    if (incItems.length === 0) errores.push(`Equipo ${idx + 1}: debe tener al menos una incidencia`);
    
    incItems.forEach((incItem, incIdx) => {
      const incId = incItem.querySelector('.incidencia-inc')?.value;
      if (!incId) errores.push(`Equipo ${idx + 1}, Incidencia ${incIdx + 1}: seleccione una incidencia`);
    });
  });

  if (errores.length) {
    mostrarAlerta('Errores encontrados:\n• ' + errores.join('\n• '), 'error');
    return false;
  }
  return true;
}

// Exponer algunas funciones por si se necesitan globalmente
window.actualizarResumen = actualizarResumen;

// ===== MODALES DE CREACIÓN =====

let tipoPersonalCreando = null; // 'jefe' o 'envia'

// Modal Crear Establecimiento
window.abrirModalCrearEstablecimiento = function() {
  document.getElementById('modalCrearEstablecimiento').style.display = 'block';
  document.getElementById('formCrearEstablecimiento').reset();
};

window.cerrarModalCrearEstablecimiento = function() {
  document.getElementById('modalCrearEstablecimiento').style.display = 'none';
  document.getElementById('formCrearEstablecimiento').reset();
};

window.guardarEstablecimiento = async function(event) {
  event.preventDefault();
  
  const nombre = document.getElementById('nuevoEstNombre').value.trim();
  const microred = document.getElementById('nuevoEstMicrored').value;
  const estado = document.getElementById('nuevoEstEstado').value;
  const feedback = document.getElementById('feedbackCrearEstablecimiento');
  if (feedback) {
    feedback.textContent = '';
    feedback.className = 'field-hint';
  }
  
  if (!nombre) {
    if (feedback) {
      feedback.textContent = 'El nombre del establecimiento es obligatorio';
      feedback.className = 'field-hint is-error';
    } else {
      mostrarAlerta('Debe ingresar el nombre del establecimiento', 'error');
    }
    return false;
  }

  const existeLocal = (window.__ESTABLECIMIENTOS || []).some(est => (est.nombre || '').toLowerCase() === nombre.toLowerCase());
  if (existeLocal) {
    if (feedback) {
      feedback.textContent = 'Ya existe un establecimiento con el mismo nombre';
      feedback.className = 'field-hint is-error';
    } else {
      mostrarAlerta('Ya existe un establecimiento con el mismo nombre', 'error');
    }
    return false;
  }
  
  try {
    const formData = new FormData();
    formData.append('nombre', nombre);
    if (microred) formData.append('idMicroRed', microred);
    formData.append('estado', estado);
    
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
    const response = await fetch('/establecimientos/crear/', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken },
      body: formData
    });
    
    if (response.ok) {
      const data = await response.json();
      
      // Agregar el nuevo establecimiento al dataset global sin recargar la página
      const nuevoEst = {
        id: data.id,
        nombre: data.nombre,
        microred: data.microred || 'N/A',
        estado: data.estado
      };
      
      if (window.__ESTABLECIMIENTOS) {
        window.__ESTABLECIMIENTOS.push(nuevoEst);
      }
      
      // Seleccionar automáticamente el establecimiento recién creado
      establecimientoSeleccionado = nuevoEst;
      const nom = document.getElementById('establecimientoSeleccionado'); if (nom) nom.value = nuevoEst.nombre;
      const hid = document.getElementById('idEstablecimiento'); if (hid) hid.value = nuevoEst.id;
      setText('mostrarNombreEst', nuevoEst.nombre);
      setText('mostrarMicroredEst', nuevoEst.microred);
      setText('mostrarEstadoEst', nuevoEst.estado);
      const info = document.getElementById('infoEstablecimiento'); if (info) info.classList.remove('hidden');
      actualizarResumen();
      
      // Cerrar modal DESPUÉS de seleccionar
      cerrarModalCrearEstablecimiento();
      mostrarToast('Establecimiento creado exitosamente', 'success');
      
    } else {
      const data = await response.json().catch(() => ({}));
      const msg = 'Error al crear establecimiento: ' + (data.error || 'Error desconocido');
      if (feedback) {
        feedback.textContent = msg;
        feedback.className = 'field-hint is-error';
      } else {
        mostrarAlerta(msg, 'error');
      }
    }
  } catch (error) {
    console.error('Error:', error);
    if (feedback) {
      feedback.textContent = 'Error de conexión al crear establecimiento';
      feedback.className = 'field-hint is-error';
    } else {
      mostrarAlerta('Error de conexión al crear establecimiento', 'error');
    }
  }
  
  return false;
};

// ============================================
// MODAL DE CONFIRMACIÓN
// ============================================
let callbackConfirmacion = null;

window.mostrarModalConfirmacion = function(titulo, mensaje, onConfirm) {
  document.getElementById('modalConfirmacionTitulo').textContent = titulo;
  document.getElementById('modalConfirmacionMensaje').textContent = mensaje;
  document.getElementById('modalConfirmacion').style.display = 'flex';
  callbackConfirmacion = onConfirm;
  
  // Enfocar el botón de confirmar
  setTimeout(() => {
    const btnConfirmar = document.querySelector('#modalConfirmacion .btn-modal.primary');
    if (btnConfirmar) btnConfirmar.focus();
  }, 100);
};

window.cerrarModalConfirmacion = function() {
  document.getElementById('modalConfirmacion').style.display = 'none';
  callbackConfirmacion = null;
};

window.confirmarAccion = function() {
  if (callbackConfirmacion && typeof callbackConfirmacion === 'function') {
    callbackConfirmacion();
  }
  cerrarModalConfirmacion();
};

// Cerrar modal con tecla ESC
document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') {
    const modal = document.getElementById('modalConfirmacion');
    if (modal && modal.style.display === 'flex') {
      cerrarModalConfirmacion();
    }
  }
});

// ========== FUNCIONES DE UTILIDAD ==========

// Mostrar toast de notificación
function mostrarToast(mensaje, tipo = 'success') {
  const toast = document.getElementById('toast');
  if (!toast) {
    // Si no existe toast, usar alerta simple
    console.warn('Toast element not found, using alert');
    alert(mensaje);
    return;
  }
  
  toast.textContent = mensaje;
  toast.className = `toast ${tipo}`;
  toast.classList.add('show');
  
  // Duración según tipo: éxito 5s, error/advertencia 6s
  const duracion = tipo === 'success' ? 5000 : 6000;
  
  setTimeout(() => {
    toast.classList.remove('show');
  }, duracion);
}

// Filtrar cargos según tipo de personal
function filtrarCargosPorTipo(tipo) {
  const cargoSelect = document.getElementById('nuevoPerCargo');
  if (!cargoSelect) return;
  
  // Guardar todas las opciones originales si no están guardadas
  if (!window.__todasLasOpciones) {
    window.__todasLasOpciones = Array.from(cargoSelect.options).map(opt => ({
      value: opt.value,
      text: opt.text
    }));
  }
  
  // Limpiar select (se agregará la opción vacía al iterar)
  cargoSelect.innerHTML = '';
  
  // Cargos de jefe de establecimiento
  const cargosJefe = [
    'jefe de establecimiento',
    'jefe',
    'gerente establecimiento',
    'gerente',
    'gerente de establecimiento'
  ];
  
  // Cargos de especialista OGI/Recepción
  // Filtrar según el tipo
  window.__todasLasOpciones.forEach(opt => {
    if (!opt.value) {
      // Siempre agregar la opción vacía
      const option = document.createElement('option');
      option.value = opt.value;
      option.text = opt.text;
      cargoSelect.add(option);
      return;
    }
    
    const textoLower = opt.text.toLowerCase();
    let agregar = false;
    
    if (tipo === 'jefe') {
      // Solo cargos de jefe
      agregar = cargosJefe.some(cargo => textoLower.includes(cargo));
    } else if (tipo === 'envia') {
      // Todos EXCEPTO jefe de establecimiento
      agregar = !cargosJefe.some(cargo => textoLower.includes(cargo));
    }
    
    if (agregar) {
      const option = document.createElement('option');
      option.value = opt.value;
      option.text = opt.text;
      cargoSelect.add(option);
    }
  });
}

// Abrir modal de búsqueda y edición de personal general
function abrirModalBuscarPersonalGeneral(personal) {
  // Crear modal si no existe
  let modal = document.getElementById('modalEditarPersonalGeneral');
  
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'modalEditarPersonalGeneral';
    modal.className = 'modal';
    modal.innerHTML = `
      <div class="modal-content" style="max-width: 1200px; width: 95%;">
        <div class="modal-header">
          <h3>Editar Personal</h3>
          <button type="button" class="modal-close" onclick="cerrarModalEditarPersonalGeneral()">×</button>
        </div>
        <div style="display: flex; gap: 1.5rem; padding: 1.5rem; max-height: 70vh;">
          <!-- PANEL IZQUIERDO: Lista de Personal -->
          <div style="flex: 0 0 380px; display: flex; flex-direction: column; gap: 1rem;">
            <div class="modal-search">
              <input type="text" id="buscarPersonalGeneral" placeholder="Buscar DNI, nombre, cargo..." style="width: 100%;">
            </div>
            <div style="display: flex; gap: 0.5rem; align-items: center;">
              <select id="registrosPorPaginaPersonal" style="flex: 1; padding: 0.5rem; border: 1px solid #e5e7eb; border-radius: 6px; font-size: 0.875rem;">
                <option value="10">10</option>
                <option value="25">25</option>
                <option value="50">50</option>
              </select>
              <span id="contadorPersonal" style="color: #6b7280; font-size: 0.875rem; white-space: nowrap;"></span>
            </div>
            <div id="listaPersonalGeneral" style="flex: 1; overflow-y: auto; border: 1px solid #e5e7eb; border-radius: 8px; padding: 0.5rem; max-height: 400px;">
              <!-- Lista dinámica -->
            </div>
            <div id="paginacionPersonal" style="display: flex; justify-content: center; gap: 0.5rem; align-items: center;"></div>
          </div>
          
          <!-- PANEL DERECHO: Formulario de Edición -->
          <div style="flex: 1; overflow-y: auto; border-left: 2px solid #e5e7eb; padding-left: 1.5rem; max-height: 520px;">
            <div id="formularioPersonalEdicion">
              <p style="text-align: center; color: #6b7280; padding: 3rem;">Seleccione un personal de la lista para editar</p>
            </div>
          </div>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-modal secondary" onclick="cerrarModalEditarPersonalGeneral()">Cerrar</button>
          <button type="button" id="btnGuardarPersonalEdicion" class="btn-modal primary" style="display: none;" onclick="guardarEdicionPersonalModal()">Guardar Cambios</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    
    // Event listener para búsqueda
    const buscarInput = modal.querySelector('#buscarPersonalGeneral');
    buscarInput.addEventListener('input', function() {
      filtrarPersonalGeneral(this.value);
    });
    
    // Event listener para cambio de registros por página
    const selectRegistros = modal.querySelector('#registrosPorPaginaPersonal');
    selectRegistros.addEventListener('change', function() {
      window.__personalPaginaActual = 1;
      cargarListaPersonalGeneral(window.__PERSONAL_GENERAL || []);
    });
  }
  
  // Guardar datos de personal
  window.__PERSONAL_GENERAL = personal;
  window.__personalPaginaActual = 1;
  
  // Cargar lista completa
  cargarListaPersonalGeneral(personal);
  
  // Mostrar modal
  modal.style.display = 'block';
  modal.querySelector('#buscarPersonalGeneral')?.focus();
}

function cargarListaPersonalGeneral(personal) {
  const lista = document.getElementById('listaPersonalGeneral');
  const contador = document.getElementById('contadorPersonal');
  const paginacion = document.getElementById('paginacionPersonal');
  if (!lista) return;
  
  lista.innerHTML = '';
  
  if (!personal || personal.length === 0) {
    lista.innerHTML = '<p style="text-align:center;padding:2rem;color:#6b7280;">No hay personal registrado</p>';
    if (contador) contador.textContent = '';
    if (paginacion) paginacion.innerHTML = '';
    return;
  }
  
  // Obtener configuración de paginación
  const registrosPorPagina = parseInt(document.getElementById('registrosPorPaginaPersonal')?.value || 10);
  const paginaActual = window.__personalPaginaActual || 1;
  
  // Calcular paginación
  const totalRegistros = personal.length;
  const totalPaginas = registrosPorPagina === 100 ? 1 : Math.ceil(totalRegistros / registrosPorPagina);
  const inicio = (paginaActual - 1) * registrosPorPagina;
  const fin = registrosPorPagina === 100 ? totalRegistros : Math.min(inicio + registrosPorPagina, totalRegistros);
  
  const personalPaginado = personal.slice(inicio, fin);
  
  // Actualizar contador
  if (contador) {
    contador.textContent = `${inicio + 1}-${fin} de ${totalRegistros}`;
  }
  
  // Renderizar lista
  personalPaginado.forEach(p => {
    const item = document.createElement('div');
    item.className = 'personal-item-edit';
    item.style.cssText = `
      padding: 0.75rem;
      border: 1px solid #e5e7eb;
      border-radius: 6px;
      margin-bottom: 0.5rem;
      cursor: pointer;
      transition: all 0.2s;
    `;
    item.innerHTML = `
      <div style="font-weight: 600; color: #1f2937; margin-bottom: 0.25rem;">
        ${p.apellidoPaterno} ${p.apellidoMaterno}, ${p.nombres}
      </div>
      <div style="font-size: 0.875rem; color: #6b7280;">
        DNI: ${p.dni} | ${p.cargo}
      </div>
    `;
    
    // Hover effect
    item.addEventListener('mouseenter', function() {
      this.style.background = '#f3f4f6';
      this.style.borderColor = '#3b82f6';
    });
    item.addEventListener('mouseleave', function() {
      if (!this.classList.contains('selected')) {
        this.style.background = 'white';
        this.style.borderColor = '#e5e7eb';
      }
    });
    
      // Click para cargar formulario de edición
      item.addEventListener('click', () => {
        // Remover selección anterior
        document.querySelectorAll('.personal-item-edit').forEach(i => {
          i.classList.remove('selected');
          i.style.background = 'white';
          i.style.borderColor = '#e5e7eb';
        });
        
        // Marcar como seleccionado
        item.classList.add('selected');
        item.style.background = '#dbeafe';
        item.style.borderColor = '#3b82f6';
        
        // Cargar formulario de edición
        cargarFormularioEdicionPersonal(p);
      });    lista.appendChild(item);
  });
  
  // Renderizar paginación
  if (paginacion && totalPaginas > 1) {
    paginacion.innerHTML = '';
    
    // Botón anterior
    const btnAnterior = document.createElement('button');
    btnAnterior.textContent = '‹';
    btnAnterior.className = 'btn-modal secondary';
    btnAnterior.style.padding = '0.5rem 0.75rem';
    btnAnterior.disabled = paginaActual === 1;
    btnAnterior.onclick = () => {
      if (paginaActual > 1) {
        window.__personalPaginaActual--;
        cargarListaPersonalGeneral(window.__PERSONAL_GENERAL || []);
      }
    };
    paginacion.appendChild(btnAnterior);
    
    // Número de página
    const pagInfo = document.createElement('span');
    pagInfo.style.cssText = 'padding: 0.5rem 1rem; font-size: 0.875rem; color: #374151;';
    pagInfo.textContent = `${paginaActual} / ${totalPaginas}`;
    paginacion.appendChild(pagInfo);
    
    // Botón siguiente
    const btnSiguiente = document.createElement('button');
    btnSiguiente.textContent = '›';
    btnSiguiente.className = 'btn-modal secondary';
    btnSiguiente.style.padding = '0.5rem 0.75rem';
    btnSiguiente.disabled = paginaActual === totalPaginas;
    btnSiguiente.onclick = () => {
      if (paginaActual < totalPaginas) {
        window.__personalPaginaActual++;
        cargarListaPersonalGeneral(window.__PERSONAL_GENERAL || []);
      }
    };
    paginacion.appendChild(btnSiguiente);
  } else if (paginacion) {
    paginacion.innerHTML = '';
  }
}

function cargarFormularioEdicionPersonal(persona) {
  const contenedor = document.getElementById('formularioPersonalEdicion');
  if (!contenedor) return;
  
  // Guardar datos originales para validaciones
  window.__personalSeleccionadoId = persona.id;
  window.__personalDniOriginal = persona.dni;
  window.__personalTelefonoOriginal = persona.telefono !== 'N/A' && persona.telefono ? persona.telefono : '';
  window.__personalCorreoOriginal = persona.correo !== 'N/A' && persona.correo ? persona.correo : '';
  
  contenedor.innerHTML = `
    <h4 style="margin: 0 0 1.5rem 0; color: #1f2937; border-bottom: 2px solid #3b82f6; padding-bottom: 0.75rem;">
      Editando: ${persona.apellidoPaterno} ${persona.apellidoMaterno}, ${persona.nombres}
    </h4>
    
    <form id="formEdicionPersonalModal" style="display: grid; gap: 1rem;">
      <input type="hidden" id="editModalPersonalId" value="${persona.id}">
      
      <div class="form-group">
        <label class="form-label required">DNI</label>
        <input type="text" id="editModalDni" class="form-input" value="${persona.dni}" maxlength="8" pattern="[0-9]{8}" required>
        <small class="field-hint">8 dígitos</small>
        <small id="editModalDniFeedback" class="validation-feedback"></small>
      </div>
      
      <div class="form-group">
        <label class="form-label required">Nombres</label>
        <input type="text" id="editModalNombres" class="form-input" value="${persona.nombres}" required>
      </div>
      
      <div class="form-group">
        <label class="form-label required">Apellido Paterno</label>
        <input type="text" id="editModalApellidoPaterno" class="form-input" value="${persona.apellidoPaterno}" required>
      </div>
      
      <div class="form-group">
        <label class="form-label required">Apellido Materno</label>
        <input type="text" id="editModalApellidoMaterno" class="form-input" value="${persona.apellidoMaterno}" required>
      </div>
      
      <div class="form-group">
        <label class="form-label">Teléfono</label>
        <input type="text" id="editModalTelefono" class="form-input" value="${persona.telefono !== 'N/A' && persona.telefono ? persona.telefono : ''}" maxlength="9" pattern="[0-9]{9}">
        <small class="field-hint">9 dígitos (opcional)</small>
        <small id="editModalTelefonoFeedback" class="validation-feedback"></small>
      </div>
      
      <div class="form-group">
        <label class="form-label">Correo</label>
        <input type="email" id="editModalCorreo" class="form-input" value="${persona.correo !== 'N/A' && persona.correo ? persona.correo : ''}">
        <small class="field-hint">Opcional</small>
        <small id="editModalCorreoFeedback" class="validation-feedback"></small>
      </div>
      
      <div class="form-group">
        <label class="form-label required">Cargo</label>
        <select id="editModalCargo" class="form-input" required>
          <option value="">Seleccione...</option>
          ${window.__CARGOS_LISTA ? window.__CARGOS_LISTA.map(c => `
            <option value="${c.id}" ${c.nombre === persona.cargo ? 'selected' : ''}>${c.nombre}</option>
          `).join('') : ''}
        </select>
      </div>
      
      <div class="form-group">
        <label class="form-label required">Área</label>
        <select id="editModalArea" class="form-input" required>
          <option value="">Seleccione...</option>
          ${window.__AREAS_LISTA ? window.__AREAS_LISTA.map(a => `
            <option value="${a.id}" ${a.nombre === persona.area ? 'selected' : ''}>${a.nombre}</option>
          `).join('') : ''}
        </select>
      </div>
    </form>
  `;
  
  // Mostrar botón de guardar
  const btnGuardar = document.getElementById('btnGuardarPersonalEdicion');
  if (btnGuardar) {
    btnGuardar.style.display = 'inline-flex';
  }
  
  // Agregar validaciones en tiempo real
  setTimeout(() => {
    const dniInput = document.getElementById('editModalDni');
    const telefonoInput = document.getElementById('editModalTelefono');
    const correoInput = document.getElementById('editModalCorreo');
    
    if (dniInput) {
      // Solo números
      dniInput.addEventListener('input', () => {
        const val = dniInput.value;
        if (val && !/^[0-9]*$/.test(val)) {
          dniInput.value = val.replace(/[^0-9]/g, '');
        }
        // Validación en tiempo real
        validarDniModalEdicion();
        clearTimeout(validacionTimerEdicion);
        validacionTimerEdicion = setTimeout(() => {
          if (dniInput.value.trim().length === 8) {
            validarDniUnicoModalEdicion(dniInput.value.trim());
          }
        }, 500);
      });
    }
    
    if (telefonoInput) {
      // Solo números
      telefonoInput.addEventListener('input', () => {
        const val = telefonoInput.value;
        if (val && !/^[0-9]*$/.test(val)) {
          telefonoInput.value = val.replace(/[^0-9]/g, '');
        }
        // Validación en tiempo real
        validarTelefonoModalEdicion();
        clearTimeout(validacionTimerEdicion);
        validacionTimerEdicion = setTimeout(() => {
          if (telefonoInput.value.trim().length === 9) {
            validarTelefonoUnicoModalEdicion(telefonoInput.value.trim());
          }
        }, 500);
      });
    }
    
    if (correoInput) {
      // Lowercase
      correoInput.addEventListener('input', () => {
        const val = correoInput.value.toLowerCase();
        if (val !== correoInput.value) {
          correoInput.value = val;
        }
        // Validación en tiempo real
        validarCorreoModalEdicion();
        clearTimeout(validacionTimerEdicion);
        validacionTimerEdicion = setTimeout(() => {
          const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
          if (emailRegex.test(correoInput.value.trim())) {
            validarCorreoUnicoModalEdicion(correoInput.value.trim());
          }
        }, 500);
      });
    }
  }, 100);
}

function guardarEdicionPersonalModal() {
  const id = document.getElementById('editModalPersonalId')?.value;
  const dni = document.getElementById('editModalDni')?.value.trim();
  const nombres = document.getElementById('editModalNombres')?.value.trim();
  const apellidoPaterno = document.getElementById('editModalApellidoPaterno')?.value.trim();
  const apellidoMaterno = document.getElementById('editModalApellidoMaterno')?.value.trim();
  const telefono = document.getElementById('editModalTelefono')?.value.trim();
  const correo = document.getElementById('editModalCorreo')?.value.trim();
  const idCargo = document.getElementById('editModalCargo')?.value;
  const idArea = document.getElementById('editModalArea')?.value;
  
  // Validaciones
  if (!dni || dni.length !== 8 || !/^[0-9]{8}$/.test(dni)) {
    mostrarAlerta('El DNI debe tener 8 d\u00edgitos num\u00e9ricos', 'error');
    return;
  }
  
  if (!nombres || !apellidoPaterno || !apellidoMaterno) {
    mostrarAlerta('Complete todos los campos obligatorios', 'error');
    return;
  }
  
  if (!idCargo || !idArea) {
    mostrarAlerta('Seleccione un cargo y un \u00e1rea', 'error');
    return;
  }
  
  if (telefono && (telefono.length !== 9 || !/^[0-9]{9}$/.test(telefono))) {
    mostrarAlerta('El tel\u00e9fono debe tener 9 d\u00edgitos num\u00e9ricos', 'error');
    return;
  }
  
  if (correo && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo)) {
    mostrarAlerta('Ingrese un correo electr\u00f3nico v\u00e1lido', 'error');
    return;
  }
  
  // Confirmar
  if (!confirm('\u00bfGuardar los cambios realizados?')) return;
  
  // Crear FormData para enviar
  const formData = new FormData();
  formData.append('dni', dni);
  formData.append('nombres', nombres);
  formData.append('apellido_paterno', apellidoPaterno);
  formData.append('apellido_materno', apellidoMaterno);
  formData.append('telefono', telefono);
  formData.append('correo', correo);
  formData.append('cargo', idCargo);
  formData.append('area', idArea);
  formData.append('csrfmiddlewaretoken', document.querySelector('[name=csrfmiddlewaretoken]')?.value || '');
  
  // Deshabilitar bot\u00f3n
  const btnGuardar = document.getElementById('btnGuardarPersonalEdicion');
  const textoOriginal = btnGuardar?.textContent || 'Guardar Cambios';
  if (btnGuardar) {
    btnGuardar.disabled = true;
    btnGuardar.textContent = 'Guardando...';
  }
  
  // Enviar con AJAX
  fetch(`/personal/editar/${id}/`, {
    method: 'POST',
    body: formData,
    headers: {
      'X-Requested-With': 'XMLHttpRequest'
    }
  })
  .then(response => response.json())
  .then(data => {
    if (data.success) {
      mostrarToast('Personal actualizado exitosamente', 'success');
      
      // Construir objeto actualizado completo
      const personaActualizada = {
        id: parseInt(data.persona.id),
        dni: data.persona.dni,
        nombres: data.persona.nombres,
        apellidoPaterno: data.persona.apellidoPaterno,
        apellidoMaterno: data.persona.apellidoMaterno,
        nombreCompleto: `${data.persona.apellidoPaterno} ${data.persona.apellidoMaterno}, ${data.persona.nombres}`,
        telefono: data.persona.telefono || 'N/A',
        correo: data.persona.correo || 'N/A',
        cargo: data.persona.cargo,
        area: data.persona.area,
        idCargo: data.persona.idCargo,
        idArea: data.persona.idArea,
        estado: data.persona.estado
      };
      
      // Actualizar window.__PERSONAL (fuente principal para búsquedas)
      if (window.__PERSONAL) {
        const globalIndex = window.__PERSONAL.findIndex(p => p.id == id);
        if (globalIndex !== -1) {
          window.__PERSONAL[globalIndex] = personaActualizada;
          console.log('✅ window.__PERSONAL actualizado:', personaActualizada);
        }
      }
      
      // Actualizar window.__PERSONAL_GENERAL (lista del modal)
      const personal = window.__PERSONAL_GENERAL || [];
      const index = personal.findIndex(p => p.id == id);
      if (index !== -1) {
        personal[index] = personaActualizada;
        cargarListaPersonalGeneral(personal);
      }
      
      // Cerrar modal despu\u00e9s de 1 segundo
      setTimeout(() => {
        cerrarModalEditarPersonalGeneral();
      }, 1000);
      
    } else {
      mostrarAlerta(data.error || 'Error al actualizar personal', 'error');
    }
  })
  .catch(error => {
    console.error('Error:', error);
    mostrarAlerta('Error de conexi\u00f3n. Por favor, intente nuevamente.', 'error');
  })
  .finally(() => {
    if (btnGuardar) {
      btnGuardar.disabled = false;
      btnGuardar.textContent = textoOriginal;
    }
  });
}

function filtrarPersonalGeneral(termino) {
  const personal = window.__PERSONAL_GENERAL || [];
  const terminoLower = (termino || '').toLowerCase();
  
  const filtrados = personal.filter(p => {
    return (
      p.dni.includes(termino) ||
      p.nombres.toLowerCase().includes(terminoLower) ||
      p.apellidoPaterno.toLowerCase().includes(terminoLower) ||
      p.apellidoMaterno.toLowerCase().includes(terminoLower) ||
      p.cargo.toLowerCase().includes(terminoLower) ||
      (p.area && p.area.toLowerCase().includes(terminoLower))
    );
  });
  
  window.__personalPaginaActual = 1;
  cargarListaPersonalGeneral(filtrados);
}

window.cerrarModalEditarPersonalGeneral = function() {
  const modal = document.getElementById('modalEditarPersonalGeneral');
  if (modal) modal.style.display = 'none';
  
  // Limpiar formulario
  const contenedor = document.getElementById('formularioPersonalEdicion');
  if (contenedor) {
    contenedor.innerHTML = '<p style="text-align: center; color: #6b7280; padding: 3rem;">Seleccione un personal de la lista para editar</p>';
  }
  
  // Ocultar botón guardar
  const btnGuardar = document.getElementById('btnGuardarPersonalEdicion');
  if (btnGuardar) btnGuardar.style.display = 'none';
  
  // Reset paginación
  window.__personalPaginaActual = 1;
};

// ===== VALIDACIONES MODAL EDICIÓN =====

// Variables para almacenar datos originales
let validacionTimerEdicion = null;

function validarDniModalEdicion() {
  const dniInput = document.getElementById('editModalDni');
  const feedback = document.getElementById('editModalDniFeedback');
  if (!dniInput || !feedback) return false;
  
  const dni = dniInput.value.trim();
  
  if (!dni) {
    feedback.textContent = 'El DNI es obligatorio';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  if (!/^[0-9]{8}$/.test(dni)) {
    feedback.textContent = 'El DNI debe tener 8 dígitos numéricos';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  feedback.textContent = '8 dígitos numéricos';
  feedback.className = 'field-hint';
  return true;
}

async function validarDniUnicoModalEdicion(dni) {
  const feedback = document.getElementById('editModalDniFeedback');
  const dniOriginal = window.__personalDniOriginal || '';
  
  if (!feedback || dni === dniOriginal) return true;
  
  try {
    const personalId = document.getElementById('editModalPersonalId')?.value || '';
    const response = await fetch(`/api/validar-dni/${dni}/?exclude_id=${personalId}`, {
      method: 'GET',
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    });
    
    const data = await response.json();
    
    if (data.existe) {
      feedback.textContent = 'Este DNI ya está registrado';
      feedback.className = 'field-hint is-error';
      return false;
    } else {
      feedback.textContent = 'DNI disponible ✓';
      feedback.className = 'field-hint is-success';
      return true;
    }
  } catch (error) {
    console.error('Error al validar DNI:', error);
    return true;
  }
}

function validarTelefonoModalEdicion() {
  const telefonoInput = document.getElementById('editModalTelefono');
  const feedback = document.getElementById('editModalTelefonoFeedback');
  if (!telefonoInput || !feedback) return true;
  
  const telefono = telefonoInput.value.trim();
  
  if (!telefono) {
    feedback.textContent = '9 dígitos numéricos (opcional)';
    feedback.className = 'field-hint';
    return true;
  }
  
  if (!/^[0-9]{9}$/.test(telefono)) {
    feedback.textContent = 'El teléfono debe tener 9 dígitos numéricos';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  feedback.textContent = '9 dígitos numéricos (opcional)';
  feedback.className = 'field-hint';
  return true;
}

async function validarTelefonoUnicoModalEdicion(telefono) {
  const feedback = document.getElementById('editModalTelefonoFeedback');
  const telefonoOriginal = window.__personalTelefonoOriginal || '';
  
  if (!feedback || !telefono || telefono === telefonoOriginal) return true;
  
  try {
    const personalId = document.getElementById('editModalPersonalId')?.value || '';
    const response = await fetch(`/api/validar-telefono/?telefono=${encodeURIComponent(telefono)}&exclude_id=${personalId}`, {
      method: 'GET',
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    });
    
    const data = await response.json();
    
    if (data.existe) {
      feedback.textContent = 'Este teléfono ya está registrado';
      feedback.className = 'field-hint is-error';
      return false;
    } else {
      feedback.textContent = 'Teléfono disponible ✓';
      feedback.className = 'field-hint is-success';
      return true;
    }
  } catch (error) {
    console.error('Error al validar teléfono:', error);
    return true;
  }
}

function validarCorreoModalEdicion() {
  const correoInput = document.getElementById('editModalCorreo');
  const feedback = document.getElementById('editModalCorreoFeedback');
  if (!correoInput || !feedback) return true;
  
  const correo = correoInput.value.trim();
  
  if (!correo) {
    feedback.textContent = 'Opcional';
    feedback.className = 'field-hint';
    return true;
  }
  
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo)) {
    feedback.textContent = 'Ingrese un correo electrónico válido';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  feedback.textContent = 'Opcional';
  feedback.className = 'field-hint';
  return true;
}

async function validarCorreoUnicoModalEdicion(correo) {
  const feedback = document.getElementById('editModalCorreoFeedback');
  const correoOriginal = window.__personalCorreoOriginal || '';
  
  if (!feedback || !correo || correo === correoOriginal) return true;
  
  try {
    const personalId = document.getElementById('editModalPersonalId')?.value || '';
    const response = await fetch(`/api/validar-correo/?correo=${encodeURIComponent(correo)}&exclude_id=${personalId}`, {
      method: 'GET',
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    });
    
    const data = await response.json();
    
    if (data.existe) {
      feedback.textContent = 'Este correo ya está registrado';
      feedback.className = 'field-hint is-error';
      return false;
    } else {
      feedback.textContent = 'Correo disponible ✓';
      feedback.className = 'field-hint is-success';
      return true;
    }
  } catch (error) {
    console.error('Error al validar correo:', error);
    return true;
  }
}

// ===== MODAL CREAR PERSONAL =====

window.abrirModalCrearPersonal = function(tipo = 'envia') {
  tipoPersonalCreando = tipo;
  document.getElementById('modalCrearPersonal').style.display = 'block';
  document.getElementById('formCrearPersonal').reset();
  
  // Filtrar cargos según el tipo de personal
  filtrarCargosPorTipo(tipo);
  
  // Agregar event listeners para validaciones
  const dniInput = document.getElementById('nuevoPerDni');
  const telefonoInput = document.getElementById('nuevoPerTelefono');
  const correoInput = document.getElementById('nuevoPerCorreo');
  const correoSugerencias = document.getElementById('correoSugerenciasModal');
  
  // Limpiar listeners anteriores clonando elementos
  if (dniInput) {
    const newDni = dniInput.cloneNode(true);
    dniInput.parentNode.replaceChild(newDni, dniInput);
    
    newDni.addEventListener('input', validarDNIModal);
    newDni.addEventListener('blur', () => {
      if (window.__dni_lookup_in_progress) return;
      const dni = newDni.value.trim();
      if (dni && dni.length === 8) {
        clearTimeout(validacionTimer);
        validacionTimer = setTimeout(() => validarDNIUnicoModal(dni, { showToast: false }), 500);
      }
    });
  }
  
  if (telefonoInput) {
    const newTel = telefonoInput.cloneNode(true);
    telefonoInput.parentNode.replaceChild(newTel, telefonoInput);
    
    newTel.addEventListener('input', validarTelefonoModal);
    newTel.addEventListener('blur', () => {
      const telefono = newTel.value.trim();
      if (telefono && telefono.length === 9) {
        clearTimeout(validacionTimer);
        validacionTimer = setTimeout(() => validarTelefonoUnicoModal(telefono), 500);
      }
    });
  }
  
  if (correoInput) {
    const newCorreo = correoInput.cloneNode(true);
    correoInput.parentNode.replaceChild(newCorreo, correoInput);
    
    newCorreo.addEventListener('input', () => {
      manejarAutocompletadoCorreoModal();
      validarCorreoModal();
    });
    
    newCorreo.addEventListener('blur', () => {
      setTimeout(() => {
        if (correoSugerencias) correoSugerencias.style.display = 'none';
      }, 200);
      
      const correo = newCorreo.value.trim();
      if (correo && validarCorreoModal()) {
        clearTimeout(validacionTimer);
        validacionTimer = setTimeout(() => validarCorreoUnicoModal(correo), 500);
      }
    });
    
    newCorreo.addEventListener('focus', () => {
      if (newCorreo.value.includes('@')) {
        manejarAutocompletadoCorreoModal();
      }
    });
    
    newCorreo.addEventListener('keydown', (e) => {
      if (!correoSugerencias || correoSugerencias.style.display !== 'block') return;
      
      const sugerencias = correoSugerencias.querySelectorAll('.email-suggestion');
      if (sugerencias.length === 0) return;
      
      const seleccionada = correoSugerencias.querySelector('.email-suggestion.selected');
      let index = -1;
      
      if (seleccionada) {
        index = Array.from(sugerencias).indexOf(seleccionada);
      }
      
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (seleccionada) seleccionada.classList.remove('selected');
        index = (index + 1) % sugerencias.length;
        sugerencias[index].classList.add('selected');
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (seleccionada) seleccionada.classList.remove('selected');
        index = index <= 0 ? sugerencias.length - 1 : index - 1;
        sugerencias[index].classList.add('selected');
      } else if (e.key === 'Enter' && seleccionada) {
        e.preventDefault();
        newCorreo.value = seleccionada.dataset.email;
        correoSugerencias.style.display = 'none';
        validarCorreoModal();
      } else if (e.key === 'Escape') {
        correoSugerencias.style.display = 'none';
      }
    });
  }
};

window.cerrarModalCrearPersonal = function() {
  document.getElementById('modalCrearPersonal').style.display = 'none';
  document.getElementById('formCrearPersonal').reset();
  tipoPersonalCreando = null;
};

// ========== VALIDACIONES PARA CREAR PERSONAL ==========

// Validación de DNI en tiempo real
function validarDNIModal() {
  const dniInput = document.getElementById('nuevoPerDni');
  const feedback = document.getElementById('dniFeedbackModal');
  
  if (!dniInput || !feedback) return true;
  
  const dni = dniInput.value.trim();
  
  if (!dni) {
    feedback.textContent = '';
    feedback.className = 'field-hint';
    return true;
  }
  
  if (!dni.match(/^\d+$/)) {
    feedback.textContent = '❌ El DNI solo debe contener números';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  if (dni.length < 8) {
    feedback.textContent = `❌ El DNI debe tener 8 dígitos (tiene ${dni.length})`;
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  if (dni.length > 8) {
    feedback.textContent = `❌ El DNI no debe pasar de 8 dígitos (tiene ${dni.length})`;
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  feedback.textContent = '✓ DNI válido';
  feedback.className = 'field-hint is-success';
  return true;
}

// Validación de teléfono en tiempo real
function validarTelefonoModal() {
  const telefonoInput = document.getElementById('nuevoPerTelefono');
  const feedback = document.getElementById('telefonoFeedbackModal');
  
  if (!telefonoInput || !feedback) return true;
  
  const telefono = telefonoInput.value.trim();
  
  if (!telefono) {
    feedback.textContent = '';
    feedback.className = 'field-hint';
    return true;
  }
  
  if (!telefono.match(/^\d+$/)) {
    feedback.textContent = '❌ Solo números permitidos';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  if (telefono.length !== 9) {
    feedback.textContent = `❌ Debe tener 9 dígitos (tiene ${telefono.length})`;
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  feedback.textContent = '✓ Teléfono válido';
  feedback.className = 'field-hint is-success';
  return true;
}

// Validación de correo en tiempo real
function validarCorreoModal() {
  const correoInput = document.getElementById('nuevoPerCorreo');
  const feedback = document.getElementById('correoFeedbackModal');
  
  if (!correoInput || !feedback) return true;
  
  const correo = correoInput.value.trim();
  
  if (!correo) {
    feedback.textContent = '';
    feedback.className = 'field-hint';
    return true;
  }
  
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(correo)) {
    feedback.textContent = '❌ Formato de correo inválido';
    feedback.className = 'field-hint is-error';
    return false;
  }
  
  feedback.textContent = '✓ Formato válido';
  feedback.className = 'field-hint is-success';
  return true;
}

// Autocompletado dinámico de correo electrónico
function manejarAutocompletadoCorreoModal() {
  const correoInput = document.getElementById('nuevoPerCorreo');
  const correoSugerencias = document.getElementById('correoSugerenciasModal');
  
  if (!correoInput || !correoSugerencias) return;
  
  const valor = correoInput.value;
  const indexArroba = valor.indexOf('@');
  
  // Si no hay @, ocultar sugerencias
  if (indexArroba === -1) {
    correoSugerencias.style.display = 'none';
    return;
  }
  
  const parteLocal = valor.substring(0, indexArroba);
  const parteDominio = valor.substring(indexArroba + 1);
  
  // Si no hay parte local, no mostrar sugerencias
  if (!parteLocal || parteLocal.length < 1) {
    correoSugerencias.style.display = 'none';
    return;
  }
  
  // Si ya está completo el dominio y es válido, no mostrar sugerencias
  if (parteDominio && dominiosCorreo.includes(parteDominio.toLowerCase())) {
    correoSugerencias.style.display = 'none';
    return;
  }
  
  // Filtrar dominios que coincidan con lo escrito (o todos si no hay nada después de @)
  const dominiosFiltrados = parteDominio === '' 
    ? dominiosCorreo 
    : dominiosCorreo.filter(dominio => 
        dominio.toLowerCase().startsWith(parteDominio.toLowerCase())
      );
  
  if (dominiosFiltrados.length === 0) {
    correoSugerencias.style.display = 'none';
    return;
  }
  
  // Mostrar sugerencias
  correoSugerencias.innerHTML = dominiosFiltrados.map(dominio => 
    `<div class="email-suggestion" data-email="${parteLocal}@${dominio}">
      ${parteLocal}<strong>@${dominio}</strong>
    </div>`
  ).join('');
  
  correoSugerencias.style.display = 'block';
  
  // Agregar evento click a cada sugerencia
  correoSugerencias.querySelectorAll('.email-suggestion').forEach(item => {
    item.addEventListener('click', () => {
      correoInput.value = item.dataset.email;
      correoSugerencias.style.display = 'none';
      validarCorreoModal();
      correoInput.focus();
    });
  });
}

// Validar unicidad de DNI con el servidor
async function validarDNIUnicoModal(dni, opts = {}) {
  const { silent = false, showToast = false } = opts;
  if (!dni || dni.length !== 8) return false;
  
  const feedback = document.getElementById('dniFeedbackModal');
  if (!feedback) return false;
  
  try {
    const response = await fetch(`/api/validar-dni/${dni}/`, {
      method: 'GET',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
      },
    });
    
    if (response.ok) {
      const data = await response.json();
      if (data.existe) {
        feedback.textContent = '❌ Este DNI ya está registrado';
        feedback.className = 'field-hint is-error';
        return true;
      } else {
        feedback.textContent = '✓ DNI disponible';
        feedback.className = 'field-hint is-success';
        return false;
      }
    }
  } catch (error) {
    // Silencioso
  }
  return false;
}

// Validar unicidad de correo con el servidor
async function validarCorreoUnicoModal(correo) {
  if (!correo || !validarCorreoModal()) return;
  
  const feedback = document.getElementById('correoFeedbackModal');
  if (!feedback) return;
  
  try {
    const response = await fetch(`/api/validar-correo/?correo=${encodeURIComponent(correo)}`, {
      method: 'GET',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
      },
    });
    
    if (response.ok) {
      const data = await response.json();
      if (data.existe) {
        feedback.textContent = '❌ Este correo ya está registrado';
        feedback.className = 'field-hint is-error';
      }
    }
  } catch (error) {
    // Silencioso
  }
}

// Validar unicidad de teléfono con el servidor
async function validarTelefonoUnicoModal(telefono) {
  if (!telefono || telefono.length !== 9) return;
  
  const feedback = document.getElementById('telefonoFeedbackModal');
  if (!feedback) return;
  
  try {
    const response = await fetch(`/api/validar-telefono/?telefono=${encodeURIComponent(telefono)}`, {
      method: 'GET',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
      },
    });
    
    if (response.ok) {
      const data = await response.json();
      if (data.existe) {
        feedback.textContent = '❌ Este teléfono ya está registrado';
        feedback.className = 'field-hint is-error';
      }
    }
  } catch (error) {
    // Silencioso
  }
}

// ========== FIN VALIDACIONES ==========

window.guardarPersonal = async function(event) {
  event.preventDefault();
  
  const dni = document.getElementById('nuevoPerDni').value.trim();
  const apellidoP = document.getElementById('nuevoPerApellidoP').value.trim();
  const apellidoM = document.getElementById('nuevoPerApellidoM').value.trim();
  const nombres = document.getElementById('nuevoPerNombres').value.trim();
  const cargo = document.getElementById('nuevoPerCargo').value;
  const area = document.getElementById('nuevoPerArea').value;
  const telefono = document.getElementById('nuevoPerTelefono').value.trim();
  const correo = document.getElementById('nuevoPerCorreo').value.trim();
  
  if (!dni || dni.length !== 8) {
    mostrarAlerta('DNI debe tener 8 dígitos', 'error');
    return false;
  }
  
  if (!apellidoP || !apellidoM || !nombres) {
    mostrarAlerta('Complete apellidos y nombres', 'error');
    return false;
  }
  
  if (!cargo || !area) {
    mostrarAlerta('Seleccione cargo y área', 'error');
    return false;
  }
  
  try {
    const formData = new FormData();
    formData.append('dni', dni);
    formData.append('apellido_paterno', apellidoP);
    formData.append('apellido_materno', apellidoM);
    formData.append('nombres', nombres);
    formData.append('cargo', cargo);
    formData.append('area', area);
    if (telefono) formData.append('telefono', telefono);
    if (correo) formData.append('correo', correo);
    
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
    const response = await fetch('/personal/crear/', {
      method: 'POST',
      headers: { 
        'X-CSRFToken': csrfToken,
        'X-Requested-With': 'XMLHttpRequest'
      },
      body: formData
    });
    
    const data = await response.json();
    
    if (response.ok && data.success) {
      // Crear objeto del nuevo personal con los datos completos del servidor
      const nuevoPersonal = {
        id: data.id,
        dni: data.dni,
        nombres: data.nombres,
        apellidoPaterno: data.apellidoPaterno,
        apellidoMaterno: data.apellidoMaterno,
        cargo: data.cargo,
        area: data.area,
        telefono: data.telefono || 'N/A',
        correo: data.correo || 'N/A',
        estado: 'ACTIVO'
      };
      
      // Actualizar datasets globales - SIEMPRE agregar a todas las listas
      // Esto permite que el personal recién creado esté disponible sin importar el tipo
      if (window.__PERSONAL) {
        window.__PERSONAL.push(nuevoPersonal);
      }
      
      // Agregar también a las listas específicas según el tipo que se está creando
      // Esto asegura que el nuevo personal aparezca inmediatamente en el modal correspondiente
      if (tipoPersonalCreando === 'jefe' && window.__PERSONAL_JEFES) {
        window.__PERSONAL_JEFES.push(nuevoPersonal);
      }
      
      if (tipoPersonalCreando === 'envia' && window.__PERSONAL) {
        // Ya está agregado arriba
      }
      
      // Actualizar las listas de los modales inmediatamente
      actualizarListasPersonal();
      
      // Seleccionar automáticamente el personal recién creado
      if (tipoPersonalCreando === 'jefe') {
        jefeSeleccionado = nuevoPersonal;
        seleccionarJefe();
      } else if (tipoPersonalCreando === 'envia') {
        personalSeleccionado = nuevoPersonal;
        seleccionarPersonal();
      }
      
      // Cerrar el modal DESPUÉS de seleccionar (para que los datos se actualicen correctamente)
      cerrarModalCrearPersonal();
      mostrarToast('Personal creado exitosamente', 'success');
      
    } else {
      // Mostrar error en modal
      const msg = data.error || 'Error desconocido';
      mostrarAlerta(msg, 'error');
    }
  } catch (error) {
    console.error('Error:', error);
    mostrarAlerta('Error de conexión al crear personal', 'error');
  }
  
  return false;
};
