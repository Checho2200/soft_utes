// Subcategorías: lógica de formulario, edición, búsqueda y paginación

document.addEventListener('DOMContentLoaded', function() {
  const formulario = document.getElementById('formSubcategoria');
  const form = document.getElementById('formularioSubcategoria');
  const btnNueva = document.getElementById('btnNuevaSubcategoria');
  const btnCancelar = document.getElementById('btnCancelar');

  if (btnNueva) {
    btnNueva.addEventListener('click', function() {
      formulario.style.display = 'block';
      form.reset();
      const hiddenId = document.getElementById('idSubcategoria');
      if (hiddenId) hiddenId.value = '';
      window.scrollTo({ top: formulario.offsetTop - 20, behavior: 'smooth' });
    });
  }

  if (btnCancelar) {
    btnCancelar.addEventListener('click', function() {
      formulario.style.display = 'none';
      form.reset();
    });
  }

  // Editar subcategoría
  document.querySelectorAll('.editar-btn').forEach(btn => {
    btn.addEventListener('click', function() {
      const id = this.dataset.id;
      const nombre = this.dataset.nombre;
      const categoria = this.dataset.categoria;

      const idInput = document.getElementById('idSubcategoria');
      const nombreInput = document.getElementById('nombreSubCategoria');
      const categoriaSelect = document.getElementById('idCategoria');

      if (idInput) idInput.value = id;
      if (nombreInput) nombreInput.value = nombre;
      if (categoriaSelect) categoriaSelect.value = categoria;

      formulario.style.display = 'block';
      window.scrollTo({ top: formulario.offsetTop - 20, behavior: 'smooth' });
    });
  });

  // Paginación y búsqueda
  const tabla = document.querySelector('.equipos-table tbody');
  const buscar = document.getElementById('buscarSubcategorias');
  const filtroCategoria = document.getElementById('filtroCategoria');
  const filtroEstado = document.getElementById('filtroEstado');
  const mostrar = document.getElementById('mostrar');
  const paginacion = document.getElementById('paginacion');
  const infoRegistros = document.getElementById('infoRegistros');

  if (!tabla || !buscar || !filtroCategoria || !filtroEstado || !mostrar || !paginacion || !infoRegistros) {
    return; // Elementos necesarios no están presentes
  }

  let todasLasFilas = Array.from(tabla.querySelectorAll('tr'));
  let filasFiltradas = [...todasLasFilas];
  let paginaActual = 1;
  let filasPorPagina = parseInt(mostrar.value);

  function mostrarPagina(pagina) {
    const inicio = (pagina - 1) * filasPorPagina;
    const fin = inicio + filasPorPagina;
    todasLasFilas.forEach(fila => (fila.style.display = 'none'));
    const filasAMostrar = filasFiltradas.slice(inicio, fin);
    filasAMostrar.forEach(fila => (fila.style.display = ''));
    actualizarInfo(pagina);
    actualizarPaginacion(pagina);
  }

  function actualizarInfo(pagina) {
    const total = filasFiltradas.length;
    const inicio = total === 0 ? 0 : (pagina - 1) * filasPorPagina + 1;
    const fin = Math.min(inicio + filasPorPagina - 1, total);

    if (total === 0) {
      infoRegistros.textContent = 'No se encontraron resultados.';
    } else if (total <= filasPorPagina) {
      infoRegistros.textContent = `Mostrando ${total} de ${total} registros`;
    } else {
      infoRegistros.textContent = `Mostrando ${inicio} a ${fin} de ${total} registros`;
    }
  }

  function actualizarPaginacion(pagina) {
    const totalPaginas = Math.ceil(filasFiltradas.length / filasPorPagina);
    paginacion.innerHTML = '';

    if (pagina > 1) {
      const prevBtn = document.createElement('button');
      prevBtn.textContent = 'Anterior';
      prevBtn.onclick = () => {
        paginaActual--;
        mostrarPagina(paginaActual);
      };
      paginacion.appendChild(prevBtn);
    }

    for (let i = Math.max(1, pagina - 2); i <= Math.min(totalPaginas, pagina + 2); i++) {
      const btn = document.createElement('button');
      btn.textContent = i;
      if (i === pagina) {
        btn.classList.add('active');
        btn.disabled = true;
      }
      btn.onclick = () => {
        paginaActual = i;
        mostrarPagina(paginaActual);
      };
      paginacion.appendChild(btn);
    }

    if (pagina < totalPaginas) {
      const nextBtn = document.createElement('button');
      nextBtn.textContent = 'Siguiente';
      nextBtn.onclick = () => {
        paginaActual++;
        mostrarPagina(paginaActual);
      };
      paginacion.appendChild(nextBtn);
    }
  }

  function aplicarFiltros() {
    const textoBusqueda = buscar.value.trim().toLowerCase();
    const categoriaSeleccionada = filtroCategoria.value;
    const estadoSeleccionado = filtroEstado.value.toLowerCase();

    filasFiltradas = todasLasFilas.filter(fila => {
      const celdas = fila.getElementsByTagName('td');
      let estado = '';
      for (let celda of celdas) {
        const estadoElement = celda.querySelector('.estado');
        if (estadoElement) {
          estado = estadoElement.textContent.trim().toLowerCase();
          break;
        }
      }

      const categoriaFila = fila.dataset.categoria;
      const textoFila = fila.textContent.toLowerCase();

      const coincideTexto = textoBusqueda === '' || textoFila.includes(textoBusqueda);
      const coincideCategoria = categoriaSeleccionada === '' || categoriaFila === categoriaSeleccionada;
      const coincideEstado = estadoSeleccionado === '' || estado === estadoSeleccionado;

      return coincideTexto && coincideCategoria && coincideEstado;
    });

    paginaActual = 1;
    mostrarPagina(paginaActual);
  }

  let timeoutBusqueda;
  buscar.addEventListener('input', () => {
    clearTimeout(timeoutBusqueda);
    timeoutBusqueda = setTimeout(aplicarFiltros, 300);
  });

  filtroCategoria.addEventListener('change', aplicarFiltros);
  filtroEstado.addEventListener('change', aplicarFiltros);

  mostrar.addEventListener('change', () => {
    filasPorPagina = parseInt(mostrar.value);
    paginaActual = 1;
    mostrarPagina(paginaActual);
  });

  // Inicializar
  aplicarFiltros();
});
