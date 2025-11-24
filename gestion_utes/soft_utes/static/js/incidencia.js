// Incidencias: lógica de formulario, edición, dependencias, búsqueda y paginación

document.addEventListener('DOMContentLoaded', function() {
  const formulario = document.getElementById('formIncidencia');
  const form = document.getElementById('formularioIncidencia');
  const btnNueva = document.getElementById('btnNuevaIncidencia');
  const btnCancelar = document.getElementById('btnCancelar');
  if (formulario) formulario.classList.add('is-hidden');

  if (btnNueva) {
    btnNueva.addEventListener('click', function() {
      if (formulario) formulario.classList.remove('is-hidden');
      if (form) form.reset();
      const hiddenId = document.getElementById('idIncidencia');
      if (hiddenId) hiddenId.value = '';
      const tipoSelect = document.getElementById('idTipoEquipo');
      if (tipoSelect) tipoSelect.value = '';
      if (formulario) {
        window.scrollTo({ top: formulario.offsetTop - 20, behavior: 'smooth' });
      }
    });
  }

  if (btnCancelar) {
    btnCancelar.addEventListener('click', function() {
      if (formulario) formulario.classList.add('is-hidden');
      if (form) form.reset();
      const tipoSelect = document.getElementById('idTipoEquipo');
      if (tipoSelect) tipoSelect.value = '';
    });
  }

  // Editar incidencia
  document.querySelectorAll('.editar-btn').forEach(btn => {
    btn.addEventListener('click', function() {
      const id = this.dataset.id;
      const descripcion = this.dataset.descripcion;
      const categoria = this.dataset.categoria;
      const tipoEquipo = this.dataset.tipoEquipo || '';

      const idInput = document.getElementById('idIncidencia');
      const descInput = document.getElementById('descripcionIncidencia');
      const catSelect = document.getElementById('idCategoria');
      const tipoSelect = document.getElementById('idTipoEquipo');

      if (idInput) idInput.value = id;
      if (descInput) descInput.value = descripcion;
      if (catSelect) catSelect.value = categoria;
      if (tipoSelect) tipoSelect.value = tipoEquipo;

      if (formulario) {
        formulario.classList.remove('is-hidden');
        window.scrollTo({ top: formulario.offsetTop - 20, behavior: 'smooth' });
      }
    });
  });

  const chipTargets = Array.from(document.querySelectorAll('[data-chip-truncate]'));
  const toggleChipState = chip => {
    if (!chip) return;
    const isOverflow = (chip.scrollWidth - chip.clientWidth) > 1 || (chip.scrollHeight - chip.clientHeight) > 1;
    chip.classList.toggle('is-truncated', isOverflow);
  };
  const refreshChips = () => chipTargets.forEach(toggleChipState);

  if (chipTargets.length) {
    refreshChips();
    window.addEventListener('resize', refreshChips);
    if (typeof ResizeObserver !== 'undefined') {
      const chipObserver = new ResizeObserver(entries => {
        entries.forEach(entry => toggleChipState(entry.target));
      });
      chipTargets.forEach(chip => chipObserver.observe(chip));
    }
  }

  const autoFilterForms = document.querySelectorAll('[data-auto-filter]');
  autoFilterForms.forEach(formElement => {
    const searchInputs = formElement.querySelectorAll('[data-auto-search]');
    searchInputs.forEach(input => {
      let debounce;
      const submitForm = () => {
        if (typeof formElement.requestSubmit === 'function') {
          formElement.requestSubmit();
        } else {
          formElement.submit();
        }
      };
      input.addEventListener('input', () => {
        clearTimeout(debounce);
        debounce = setTimeout(submitForm, 450);
      });
    });
  });

});
