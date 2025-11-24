document.addEventListener('DOMContentLoaded', () => {
  const formCard = document.getElementById('personalFormCard');
  const form = document.getElementById('personalForm');
  const toggleFormButton = document.getElementById('toggleFormButton');
  const closeFormButton = document.getElementById('closeFormButton');
  const cancelFormButton = document.getElementById('cancelFormButton');
  const submitFormButton = document.getElementById('submitFormButton');
  const formTitle = document.getElementById('formTitle');
  const formSubtitle = document.getElementById('formSubtitle');

  const dniInput = document.getElementById('dni');
  const nombresInput = document.getElementById('nombres');
  const apellidoPaternoInput = document.getElementById('apellido_paterno');
  const apellidoMaternoInput = document.getElementById('apellido_materno');
  const telefonoInput = document.getElementById('telefono');
  const correoInput = document.getElementById('correo');
  const correoSugerencias = document.getElementById('correoSugerencias');
  const areaSelect = document.getElementById('area');
  const cargoSelect = document.getElementById('cargo');
  const dniLookupButton = document.getElementById('dniLookupButton');
  const dniFeedback = document.getElementById('dniFeedback');
  const telefonoFeedback = document.getElementById('telefonoFeedback');
  const correoFeedback = document.getElementById('correoFeedback');

  const tableBody = document.getElementById('personalTableBody');
  const searchInput = document.getElementById('searchInput');
  const statusFilter = document.getElementById('statusFilter');
  const tableEmptyMessage = document.getElementById('tableEmptyMessage');
  
  // Controles de paginación
  const recordsPerPageSelect = document.getElementById('recordsPerPage');
  const prevPageButton = document.getElementById('prevPage');
  const nextPageButton = document.getElementById('nextPage');
  const currentPageSpan = document.getElementById('currentPage');
  const totalPagesSpan = document.getElementById('totalPages');
  const rangeStartSpan = document.getElementById('rangeStart');
  const rangeEndSpan = document.getElementById('rangeEnd');
  const totalRecordsSpan = document.getElementById('totalRecords');

  const rows = Array.from(tableBody?.querySelectorAll('[data-row]') || []);
  let searchTimer = null;
  let validacionTimer = null;
  let currentPage = 1;
  let recordsPerPage = 10;
  let filteredRows = [...rows];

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

  const normalise = (value) => value
    ? value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
    : '';

  // Función para mostrar modal de notificación
  const mostrarModalNotificacion = (mensaje, tipo = 'error') => {
    const modal = document.getElementById('modalNotificacion');
    const modalIcon = document.getElementById('modalIcon');
    const modalTitulo = document.getElementById('modalTitulo');
    const modalMensaje = document.getElementById('modalMensaje');
    
    if (tipo === 'error') {
      modalIcon.style.backgroundColor = '#fef2f2';
      modalIcon.querySelector('svg').style.color = '#ef4444';
      modalTitulo.textContent = 'Error de validación';
    } else if (tipo === 'success') {
      modalIcon.style.backgroundColor = '#dcfce7';
      modalIcon.querySelector('svg').innerHTML = `
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
        <polyline points="22 4 12 14.01 9 11.01"></polyline>
      `;
      modalIcon.querySelector('svg').style.color = '#16a34a';
      modalTitulo.textContent = 'Éxito';
    }
    
    modalMensaje.textContent = mensaje;
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  };

  window.cerrarModalNotificacion = () => {
    const modal = document.getElementById('modalNotificacion');
    modal.classList.remove('active');
    document.body.style.overflow = '';
  };

  // Función para mostrar toast
  const mostrarToast = (mensaje, tipo = 'success') => {
    let toast = document.getElementById('toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'toast';
      toast.className = 'toast';
      document.body.appendChild(toast);
    }
    
    toast.textContent = mensaje;
    toast.className = `toast ${tipo} active`;
    
    setTimeout(() => {
      toast.style.animation = 'slideOutRight 0.3s ease-out';
      setTimeout(() => {
        toast.classList.remove('active');
        toast.style.animation = '';
      }, 300);
    }, 3000);
  };

  // Validación de DNI en tiempo real
  const validarDNI = () => {
    const dni = (dniInput.value || '').trim();
    
    if (!dni) {
      dniFeedback.textContent = '';
      dniFeedback.className = 'field-hint';
      return false;
    }
    
    if (!/^\d+$/.test(dni)) {
      dniFeedback.textContent = '❌ El DNI solo debe contener números';
      dniFeedback.className = 'field-hint is-error';
      return false;
    }
    
    if (dni.length < 8) {
      dniFeedback.textContent = `⚠️ El DNI debe tener 8 dígitos (tiene ${dni.length})`;
      dniFeedback.className = 'field-hint is-warning';
      return false;
    }
    
    if (dni.length > 8) {
      dniFeedback.textContent = `❌ El DNI no debe pasar de 8 dígitos (tiene ${dni.length})`;
      dniFeedback.className = 'field-hint is-error';
      return false;
    }
    
    dniFeedback.textContent = '✓ DNI válido';
    dniFeedback.className = 'field-hint is-success';
    return true;
  };

  // Validación de teléfono en tiempo real
  const validarTelefono = () => {
    const telefono = (telefonoInput.value || '').trim();
    
    if (!telefono) {
      telefonoFeedback.textContent = '';
      telefonoFeedback.className = 'field-hint';
      return true; // Teléfono es opcional
    }
    
    if (!/^\d+$/.test(telefono)) {
      telefonoFeedback.textContent = '❌ Solo números';
      telefonoFeedback.className = 'field-hint is-error';
      return false;
    }
    
    if (telefono.length !== 9) {
      telefonoFeedback.textContent = `⚠️ Debe tener 9 dígitos (tiene ${telefono.length})`;
      telefonoFeedback.className = 'field-hint is-warning';
      return false;
    }
    
    telefonoFeedback.textContent = '✓ Teléfono válido';
    telefonoFeedback.className = 'field-hint is-success';
    return true;
  };

  // Validación de correo en tiempo real
  const validarCorreo = () => {
    const correo = (correoInput.value || '').trim();
    
    if (!correo) {
      correoFeedback.textContent = '';
      correoFeedback.className = 'field-hint';
      return true; // Correo es opcional
    }
    
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(correo)) {
      correoFeedback.textContent = '❌ Formato de correo inválido';
      correoFeedback.className = 'field-hint is-error';
      return false;
    }
    
    correoFeedback.textContent = '✓ Formato válido';
    correoFeedback.className = 'field-hint is-success';
    return true;
  };

  // Autocompletado dinámico de correo electrónico
  const manejarAutocompletadoCorreo = () => {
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
        validarCorreo();
        correoInput.focus();
      });
    });
  };

  // Validar unicidad de DNI con el servidor
  const validarDNIUnico = async (dni) => {
    if (!dni || dni.length !== 8) return;
    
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
          dniFeedback.textContent = '❌ Este DNI ya está registrado';
          dniFeedback.className = 'field-hint is-error';
        }
      }
    } catch (error) {
      // Silencioso, no interrumpir al usuario
    }
  };

  // Validar unicidad de correo con el servidor
  const validarCorreoUnico = async (correo) => {
    if (!correo || !validarCorreo()) return;
    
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
          correoFeedback.textContent = '❌ Este correo ya está registrado';
          correoFeedback.className = 'field-hint is-error';
        }
      }
    } catch (error) {
      // Silencioso
    }
  };

  // Validar unicidad de teléfono con el servidor
  const validarTelefonoUnico = async (telefono) => {
    if (!telefono || telefono.length !== 9) return;
    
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
          telefonoFeedback.textContent = '❌ Este teléfono ya está registrado';
          telefonoFeedback.className = 'field-hint is-error';
        }
      }
    } catch (error) {
      // Silencioso
    }
  };

  const resetForm = () => {
    if (!form) {
      return;
    }
    form.reset();
    form.action = form?.dataset.createUrl || '';
    form.dataset.mode = 'create';
    dniFeedback.textContent = '';
    dniFeedback.className = 'field-hint';
    telefonoFeedback.textContent = '';
    telefonoFeedback.className = 'field-hint';
    correoFeedback.textContent = '';
    correoFeedback.className = 'field-hint';
    submitFormButton.textContent = 'Guardar';
    formTitle.textContent = 'Registrar personal';
    formSubtitle.textContent = 'Completa los datos para crear un nuevo registro.';
    dniInput.removeAttribute('readonly');
    nombresInput.removeAttribute('readonly');
    apellidoPaternoInput.removeAttribute('readonly');
    apellidoMaternoInput.removeAttribute('readonly');
  };

  const closeForm = () => {
    if (!formCard) {
      return;
    }
    formCard.hidden = true;
    resetForm();
    if (toggleFormButton) {
      toggleFormButton.disabled = false;
    }
  };

  const openForm = (mode, row) => {
    if (!formCard) {
      return;
    }
    formCard.hidden = false;
    form.dataset.mode = mode;
    if (toggleFormButton) {
      toggleFormButton.disabled = true;
    }

    if (mode === 'create') {
      resetForm();
    } else if (row) {
      formTitle.textContent = 'Editar personal';
      formSubtitle.textContent = 'Actualiza la información y guarda los cambios.';
      submitFormButton.textContent = 'Actualizar';

      dniInput.value = row.dataset.dni || '';
      nombresInput.value = row.dataset.nombres || '';
  apellidoPaternoInput.value = row.dataset.apellidoPaterno || '';
  apellidoMaternoInput.value = row.dataset.apellidoMaterno || '';
      telefonoInput.value = row.dataset.telefono || '';
      correoInput.value = row.dataset.correo || '';
      areaSelect.value = row.dataset.area || '';
      cargoSelect.value = row.dataset.cargo || '';

      dniInput.setAttribute('readonly', 'readonly');
      nombresInput.removeAttribute('readonly');
      apellidoPaternoInput.removeAttribute('readonly');
      apellidoMaternoInput.removeAttribute('readonly');

  form.action = row.dataset.updateUrl || form.dataset.createUrl || '';
    }

    formCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const applyFilters = () => {
    const searchTerm = normalise(searchInput?.value || '');
    const status = (statusFilter?.value || '').toLowerCase();

    // Filtrar filas
    filteredRows = rows.filter((row) => {
      const estadoFila = (row.dataset.estado || '').toLowerCase();
      const hayCoincidenciaEstado = !status || estadoFila === status;
      const hayCoincidenciaTexto = !searchTerm || normalise([
        row.dataset.dni,
        row.dataset.nombres,
        row.dataset.apellidoPaterno,
        row.dataset.apellidoMaterno,
        row.dataset.correo,
        row.dataset.telefono,
      ].join(' ')).includes(searchTerm);

      return hayCoincidenciaEstado && hayCoincidenciaTexto;
    });

    // Resetear a la primera página cuando cambian los filtros
    currentPage = 1;
    updatePagination();
  };

  const updatePagination = () => {
    const totalRecords = filteredRows.length;
    const totalPages = Math.ceil(totalRecords / recordsPerPage) || 1;
    const startIndex = (currentPage - 1) * recordsPerPage;
    const endIndex = Math.min(startIndex + recordsPerPage, totalRecords);

    // Ocultar todas las filas primero
    rows.forEach(row => row.hidden = true);

    // Mostrar solo las filas de la página actual
    filteredRows.slice(startIndex, endIndex).forEach(row => {
      row.hidden = false;
    });

    // Actualizar información de paginación
    if (totalRecordsSpan) totalRecordsSpan.textContent = totalRecords;
    if (rangeStartSpan) rangeStartSpan.textContent = totalRecords > 0 ? startIndex + 1 : 0;
    if (rangeEndSpan) rangeEndSpan.textContent = endIndex;
    if (currentPageSpan) currentPageSpan.textContent = currentPage;
    if (totalPagesSpan) totalPagesSpan.textContent = totalPages;

    // Actualizar estado de botones
    if (prevPageButton) {
      prevPageButton.disabled = currentPage === 1;
    }
    if (nextPageButton) {
      nextPageButton.disabled = currentPage === totalPages;
    }

    // Mostrar/ocultar mensaje vacío
    if (tableEmptyMessage) {
      tableEmptyMessage.hidden = totalRecords > 0;
    }
  };

  const changePage = (direction) => {
    const totalPages = Math.ceil(filteredRows.length / recordsPerPage) || 1;
    if (direction === 'prev' && currentPage > 1) {
      currentPage--;
    } else if (direction === 'next' && currentPage < totalPages) {
      currentPage++;
    }
    updatePagination();
  };

  const changeRecordsPerPage = () => {
    recordsPerPage = parseInt(recordsPerPageSelect.value) || 10;
    currentPage = 1;
    updatePagination();
  };

  const requestNavigation = (message, url) => {
    if (!url) {
      return;
    }
    if (window.confirm(message)) {
      window.location.href = url;
    }
  };

  const handleDniLookup = async () => {
    const dni = (dniInput.value || '').trim();
    if (!validarDNI()) {
      dniInput.focus();
      return;
    }

    dniFeedback.textContent = 'Consultando información…';
    dniFeedback.className = 'field-hint is-loading';

    try {
      const response = await fetch(`/api/dni/${dni}/`);
      if (!response.ok) {
        throw new Error('No se pudo consultar el DNI.');
      }

      const data = await response.json();
      if (data.nombres || data.apellidos || data.apellido_paterno || data.apellido_materno || data.apellidoPaterno || data.apellidoMaterno) {
        if (data.nombres) {
          nombresInput.value = data.nombres;
        }

        const apellidoPaterno = data.apellido_paterno || data.apellidoPaterno;
        const apellidoMaterno = data.apellido_materno || data.apellidoMaterno;

        if (apellidoPaterno || apellidoMaterno) {
          if (apellidoPaterno) {
            apellidoPaternoInput.value = apellidoPaterno;
          }
          if (apellidoMaterno) {
            apellidoMaternoInput.value = apellidoMaterno;
          }
        } else if (data.apellidos) {
          const partes = data.apellidos.trim().split(/\s+/);
          if (partes.length >= 2) {
            apellidoPaternoInput.value = partes.shift();
            apellidoMaternoInput.value = partes.join(' ');
          } else {
            apellidoPaternoInput.value = data.apellidos;
            apellidoMaternoInput.value = '';
          }
        }

        nombresInput.removeAttribute('readonly');
        apellidoPaternoInput.removeAttribute('readonly');
        apellidoMaternoInput.removeAttribute('readonly');
        dniFeedback.textContent = 'Datos cargados correctamente. Puedes ajustarlos si lo necesitas.';
        dniFeedback.className = 'field-hint is-success';
      } else {
        dniFeedback.textContent = 'No se encontraron datos, completa los campos manualmente.';
        dniFeedback.className = 'field-hint is-warning';
        nombresInput.removeAttribute('readonly');
        apellidoPaternoInput.removeAttribute('readonly');
        apellidoMaternoInput.removeAttribute('readonly');
      }
    } catch (error) {
      dniFeedback.textContent = error.message || 'Ocurrió un error al consultar el DNI.';
      dniFeedback.className = 'field-hint is-error';
      nombresInput.removeAttribute('readonly');
      apellidoPaternoInput.removeAttribute('readonly');
      apellidoMaternoInput.removeAttribute('readonly');
    }
  };

  // Interceptar el envío del formulario para manejar errores con modal
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      
      const isEditMode = form.dataset.mode === 'edit';
      
      // Validar antes de enviar
      const isDniValid = validarDNI();
      const isTelefonoValid = validarTelefono();
      const isCorreoValid = validarCorreo();
      
      if (!isDniValid || !isTelefonoValid || !isCorreoValid) {
        mostrarModalNotificacion('Por favor, corrija los errores en el formulario antes de continuar.');
        return;
      }
      
      const formData = new FormData(form);
      const submitButton = submitFormButton;
      const originalText = submitButton.textContent;
      
      submitButton.disabled = true;
      submitButton.textContent = isEditMode ? 'Actualizando...' : 'Guardando...';
      
      try {
        const response = await fetch(form.action, {
          method: 'POST',
          body: formData,
          headers: {
            'X-Requested-With': 'XMLHttpRequest',
          },
        });
        
        const data = await response.json();
        
        if (response.ok && data.success) {
          mostrarToast(isEditMode ? 'Personal actualizado exitosamente' : 'Personal registrado exitosamente', 'success');
          closeForm();
          // Recargar página para actualizar tabla
          setTimeout(() => {
            window.location.reload();
          }, 1000);
        } else if (data.error) {
          // Mostrar error en modal sin limpiar el formulario
          mostrarModalNotificacion(data.error, 'error');
          
          // Si hay un campo específico con error, enfocarlo
          if (data.field) {
            const errorField = document.getElementById(data.field);
            if (errorField) {
              errorField.focus();
              errorField.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
          }
        } else {
          mostrarModalNotificacion('Error al procesar la solicitud', 'error');
        }
      } catch (error) {
        console.error('Error:', error);
        mostrarModalNotificacion('Error de conexión. Por favor, intente nuevamente.', 'error');
      } finally {
        submitButton.disabled = false;
        submitButton.textContent = originalText;
      }
    });
  }

  // Listeners de controles principales
  if (toggleFormButton) {
    toggleFormButton.addEventListener('click', () => openForm('create'));
  }

  if (closeFormButton) {
    closeFormButton.addEventListener('click', closeForm);
  }

  if (cancelFormButton) {
    cancelFormButton.addEventListener('click', closeForm);
  }

  if (dniLookupButton) {
    dniLookupButton.addEventListener('click', handleDniLookup);
  }

  if (dniInput) {
    dniInput.addEventListener('input', validarDNI);
    dniInput.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        handleDniLookup();
      }
    });
    dniInput.addEventListener('blur', () => {
      const dni = dniInput.value.trim();
      if (dni && dni.length === 8) {
        clearTimeout(validacionTimer);
        validacionTimer = setTimeout(() => validarDNIUnico(dni), 500);
      }
    });
  }

  if (telefonoInput) {
    telefonoInput.addEventListener('input', validarTelefono);
    telefonoInput.addEventListener('blur', () => {
      const telefono = telefonoInput.value.trim();
      if (telefono && telefono.length === 9) {
        clearTimeout(validacionTimer);
        validacionTimer = setTimeout(() => validarTelefonoUnico(telefono), 500);
      }
    });
  }

  if (correoInput) {
    correoInput.addEventListener('input', () => {
      manejarAutocompletadoCorreo();
      validarCorreo();
    });
    
    correoInput.addEventListener('blur', () => {
      setTimeout(() => {
        correoSugerencias.style.display = 'none';
      }, 200);
      
      const correo = correoInput.value.trim();
      if (correo && validarCorreo()) {
        clearTimeout(validacionTimer);
        validacionTimer = setTimeout(() => validarCorreoUnico(correo), 500);
      }
    });
    
    correoInput.addEventListener('focus', () => {
      if (correoInput.value.includes('@')) {
        manejarAutocompletadoCorreo();
      }
    });
    
    correoInput.addEventListener('keydown', (e) => {
      if (correoSugerencias.style.display !== 'block') return;
      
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
        correoInput.value = seleccionada.dataset.email;
        correoSugerencias.style.display = 'none';
        validarCorreo();
      } else if (e.key === 'Escape') {
        correoSugerencias.style.display = 'none';
      }
    });
  }

  // Buscador con pequeño debounce
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      if (searchTimer) {
        clearTimeout(searchTimer);
      }
      searchTimer = setTimeout(() => {
        applyFilters();
      }, 200);
    });
  }

  statusFilter?.addEventListener('change', applyFilters);

  // Event listeners para paginación
  if (recordsPerPageSelect) {
    recordsPerPageSelect.addEventListener('change', changeRecordsPerPage);
  }

  if (prevPageButton) {
    prevPageButton.addEventListener('click', () => changePage('prev'));
  }

  if (nextPageButton) {
    nextPageButton.addEventListener('click', () => changePage('next'));
  }

  // Acciones por fila
  rows.forEach((row) => {
    row.querySelector('.js-edit')?.addEventListener('click', () => openForm('edit', row));
    row.querySelector('.js-delete')?.addEventListener('click', () => {
      requestNavigation('¿Deseas eliminar este registro?', row.dataset.deleteUrl);
    });
    row.querySelector('.js-reactivate')?.addEventListener('click', () => {
      requestNavigation('¿Deseas reactivar este registro?', row.dataset.reactivateUrl);
    });
  });

  // Cerrar modal con tecla Escape
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      cerrarModalNotificacion();
    }
  });

  // Cerrar modal al hacer clic fuera
  document.getElementById('modalNotificacion')?.addEventListener('click', function(e) {
    if (e.target === this) {
      cerrarModalNotificacion();
    }
  });

  // Inicializar paginación
  applyFilters();
});
