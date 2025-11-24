document.addEventListener("DOMContentLoaded", () => {
  const btnMostrar = document.getElementById("btnMostrarMicrored");
  const btnCancelar = document.getElementById("btnCancelarMicrored");
  const formWrapper = document.getElementById("formMicrored");
  const form = document.getElementById("microredForm");
  const inputId = document.getElementById("idMicrored");
  const inputNombre = document.getElementById("nombreMicrored");
  const inputEstado = document.getElementById("estadoMicrored");

  const tabla = document.getElementById("tablaMicrored");
  const buscar = document.getElementById("buscarMicrored");
  const mostrar = document.getElementById("microredMostrar");
  const filtroEstado = document.getElementById("microredFiltroEstado");
  const paginacion = document.getElementById("microredPaginacion");
  const infoRegistros = document.getElementById("microredInfo");

  let todasLasFilas = Array.from(tabla.querySelectorAll("tr"));
  let rows = [...todasLasFilas];
  let paginaActual = 1;
  let filasPorPagina = parseInt(mostrar.value, 10);

  const resetForm = () => {
    form.action = MICRORED_CREATE_URL;
    form.reset();
    inputId.value = "";
    inputEstado.value = "ACTIVO";
  };

  btnMostrar.addEventListener("click", () => {
    formWrapper.style.display = "block";
    btnMostrar.style.display = "none";
    resetForm();
  });

  btnCancelar.addEventListener("click", () => {
    formWrapper.style.display = "none";
    btnMostrar.style.display = "inline-block";
    resetForm();
  });

  document.querySelectorAll(".btn-microred-editar").forEach(btn => {
    btn.addEventListener("click", () => {
      inputId.value = btn.dataset.id;
      inputNombre.value = btn.dataset.nombre;
      inputEstado.value = (btn.dataset.estado || "ACTIVO").toUpperCase();
      form.action = btn.dataset.editUrl;
      formWrapper.style.display = "block";
      btnMostrar.style.display = "none";
    });
  });

  const mostrarPagina = pagina => {
    const inicio = (pagina - 1) * filasPorPagina;
    const fin = inicio + filasPorPagina;

    todasLasFilas.forEach(fila => {
      fila.style.display = "none";
    });

    rows.forEach((fila, index) => {
      if (index >= inicio && index < fin) {
        fila.style.display = "";
      }
    });

    actualizarInfo(pagina);
    actualizarPaginacion(pagina);
  };

  const actualizarInfo = pagina => {
    const total = rows.length;
    const inicio = total === 0 ? 0 : (pagina - 1) * filasPorPagina + 1;
    const fin = Math.min(inicio + filasPorPagina - 1, total);

    infoRegistros.textContent = total === 0
      ? "No se encontraron resultados."
      : `Mostrando de ${inicio} a ${fin} de ${total} registros`;
  };

  const actualizarPaginacion = pagina => {
    const totalPaginas = Math.ceil(rows.length / filasPorPagina) || 1;
    paginacion.innerHTML = "";

    if (pagina > 1) {
      const prev = document.createElement("button");
      prev.textContent = "Anterior";
      prev.onclick = () => {
        paginaActual -= 1;
        mostrarPagina(paginaActual);
      };
      paginacion.appendChild(prev);
    }

    for (let i = 1; i <= totalPaginas; i += 1) {
      const btn = document.createElement("button");
      btn.textContent = i;
      if (i === pagina) {
        btn.classList.add("active");
      }
      btn.onclick = () => {
        paginaActual = i;
        mostrarPagina(i);
      };
      paginacion.appendChild(btn);
    }

    if (pagina < totalPaginas) {
      const next = document.createElement("button");
      next.textContent = "Siguiente";
      next.onclick = () => {
        paginaActual += 1;
        mostrarPagina(paginaActual);
      };
      paginacion.appendChild(next);
    }
  };

  const aplicarFiltros = () => {
    const texto = buscar.value.toLowerCase();
    const estado = filtroEstado.value.trim();

    rows = todasLasFilas.filter(row => {
      const contenido = row.textContent.toLowerCase();
      const estadoSpan = row.querySelector(".estado");
      const estadoFila = estadoSpan
        ? (estadoSpan.classList.contains("activo") ? "activo" : "inactivo")
        : "";

      const coincideTexto = contenido.includes(texto);
      const coincideEstado = estado === "" || estado === estadoFila;

      return coincideTexto && coincideEstado;
    });

    paginaActual = 1;
    mostrarPagina(paginaActual);
  };

  buscar.addEventListener("keyup", aplicarFiltros);
  mostrar.addEventListener("change", () => {
    filasPorPagina = parseInt(mostrar.value, 10);
    paginaActual = 1;
    mostrarPagina(paginaActual);
  });
  filtroEstado.addEventListener("change", aplicarFiltros);

  aplicarFiltros();
});
