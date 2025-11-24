/**
 * Orden de Servicio - Edición Moderna
 * Gestión de interacciones y análisis inteligente
 */

(function() {
    'use strict';

    // Inicialización cuando el DOM esté listo
    document.addEventListener('DOMContentLoaded', function() {
        initializeFormHandlers();
        initializeCatalogSelects();
        initializeFormValidation();
    });

    /**
     * Inicializa los manejadores del formulario
     */
    function initializeFormHandlers() {
        const estadoSelect = document.getElementById('idEstadoDeServicio');
        const observacionesCambio = document.getElementById('observacionesCambio');
        const cancelarBtn = document.getElementById('cancelarEdicion');
        const form = document.getElementById('ordenEditForm');

        if (!estadoSelect || !form) {
            console.warn('Elementos del formulario no encontrados');
            return;
        }

        const estadoOriginal = estadoSelect ? estadoSelect.value : '';

        // Mostrar/ocultar observaciones de cambio de estado
        estadoSelect.addEventListener('change', function() {
            if (this.value !== estadoOriginal) {
                observacionesCambio?.classList.remove('hidden');
            } else {
                observacionesCambio?.classList.add('hidden');
            }
        });

        // Cancelar edición
        if (cancelarBtn) {
            cancelarBtn.addEventListener('click', function() {
                if (confirm('¿Seguro que deseas cancelar? Se perderán los cambios no guardados.')) {
                    window.history.back();
                }
            });
        }
    }

    /**
     * Inicializa selects anidados de catálogo (Diag -> Solución -> Recomendación)
     */
    function initializeCatalogSelects() {
        const diagData = window.__DIAG_CATALOG || [];
        const solData = window.__SOL_CATALOG || [];
        const recData = window.__REC_CATALOG || [];

        const diagSelects = document.querySelectorAll('.catalogo-diagnostico');
        const solSelects = document.querySelectorAll('.catalogo-solucion');
        const recSelects = document.querySelectorAll('.catalogo-recomendacion');

        const selectByDetalle = {};

        diagSelects.forEach(sel => {
            const detalleId = sel.dataset.detalle;
            selectByDetalle[detalleId] = selectByDetalle[detalleId] || {};
            selectByDetalle[detalleId].diag = sel;
        });
        solSelects.forEach(sel => {
            const detalleId = sel.dataset.detalle;
            selectByDetalle[detalleId] = selectByDetalle[detalleId] || {};
            selectByDetalle[detalleId].sol = sel;
        });
        recSelects.forEach(sel => {
            const detalleId = sel.dataset.detalle;
            selectByDetalle[detalleId] = selectByDetalle[detalleId] || {};
            selectByDetalle[detalleId].rec = sel;
        });

        Object.entries(selectByDetalle).forEach(([detalleId, sels]) => {
            const diagSel = sels.diag;
            const solSel = sels.sol;
            const recSel = sels.rec;

            const incidenciaId = diagSel?.dataset.incidencia || '';
            const preDiag = (diagSel?.dataset.preselect || '').trim();
            const preSol = (solSel?.dataset.preselect || '').trim();
            const preRec = (recSel?.dataset.preselect || '').trim();

            // poblar diagnósticos
            if (diagSel) {
                fillSelect(diagSel, diagData.filter(d => !incidenciaId || String(d.incidencia_id) === incidenciaId), preDiag, 'nombre');
            }

            function currentDiagId() {
                const val = diagSel?.value || '';
                const found = diagData.find(d => d.nombre === val && (!incidenciaId || String(d.incidencia_id) === incidenciaId));
                return found ? found.idDiagnosticoCatalogo : null;
            }

            function currentSolId() {
                const val = solSel?.value || '';
                const diagId = currentDiagId();
                const found = solData.find(s => s.nombre === val && (!diagId || s.diagnostico_id === diagId));
                return found ? found.idSolucionCatalogo : null;
            }

            // poblar soluciones
            if (solSel) {
                const diagId = currentDiagId();
                fillSelect(solSel, solData.filter(s => !diagId || s.diagnostico_id === diagId), preSol, 'nombre');
            }

            // poblar recomendaciones
            if (recSel) {
                const solId = currentSolId();
                fillSelect(recSel, recData.filter(r => !solId || r.solucion_id === solId), preRec, 'nombre');
            }

            // Handlers de cascada
            if (diagSel && solSel) {
                diagSel.addEventListener('change', () => {
                    const diagId = currentDiagId();
                    fillSelect(solSel, solData.filter(s => !diagId || s.diagnostico_id === diagId), '', 'nombre');
                    fillSelect(recSel, [], '', 'nombre');
                });
            }
            if (solSel && recSel) {
                solSel.addEventListener('change', () => {
                    const solId = currentSolId();
                    fillSelect(recSel, recData.filter(r => !solId || r.solucion_id === solId), '', 'nombre');
                });
            }
        });
    }

    function fillSelect(selectEl, items, preselect, labelKey) {
        if (!selectEl) return;
        const valPrev = preselect || '';
        selectEl.innerHTML = '<option value="">Seleccione</option>';
        items.forEach(item => {
            const val = item[labelKey];
            const opt = document.createElement('option');
            opt.value = val;
            opt.textContent = val;
            if (val && val === valPrev) opt.selected = true;
            selectEl.appendChild(opt);
        });
    }

    /**
     * Ajusta automáticamente la altura de un textarea según su contenido
     * @param {HTMLElement} textarea - Textarea a ajustar
     */
    function autoResizeTextarea(textarea) {
        textarea.style.height = 'auto';
        textarea.style.height = Math.max(80, textarea.scrollHeight) + 'px';
    }

    /**
     * Muestra estado de éxito en el botón
     * @param {HTMLElement} button - Botón
     * @param {string} originalContent - Contenido original
     */
    function showSuccess(button, originalContent) {
        button.innerHTML = '<i class="fas fa-check-circle"></i> Análisis completado';
        button.style.background = 'linear-gradient(135deg, #10b981 0%, #059669 100%)';
        button.style.boxShadow = '0 4px 12px rgba(16, 185, 129, 0.4)';

        setTimeout(() => {
            button.innerHTML = originalContent;
            button.style.background = '';
            button.style.boxShadow = '';
            button.disabled = false;
        }, 2500);
    }

    /**
     * Muestra estado de error en el botón
     * @param {HTMLElement} button - Botón
     * @param {string} originalContent - Contenido original
     */
    function showError(button, originalContent) {
        button.innerHTML = '<i class="fas fa-exclamation-triangle"></i> Error al analizar';
        button.style.background = 'linear-gradient(135deg, #ef4444 0%, #dc2626 100%)';
        button.style.boxShadow = '0 4px 12px rgba(239, 68, 68, 0.4)';

        setTimeout(() => {
            button.innerHTML = originalContent;
            button.style.background = '';
            button.style.boxShadow = '';
            button.disabled = false;
        }, 3000);
    }

    /**
     * Muestra una notificación toast
     * @param {string} message - Mensaje a mostrar
     * @param {string} type - Tipo de notificación (success, error, info)
     */
    function showNotification(message, type = 'info') {
        // Crear elemento de notificación
        const notification = document.createElement('div');
        notification.className = `modern-notification modern-notification--${type}`;
        notification.innerHTML = `
            <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : 'info-circle'}"></i>
            <span>${message}</span>
        `;

        // Agregar al DOM
        document.body.appendChild(notification);

        // Animar entrada
        setTimeout(() => notification.classList.add('show'), 10);

        // Remover después de 4 segundos
        setTimeout(() => {
            notification.classList.remove('show');
            setTimeout(() => notification.remove(), 300);
        }, 4000);
    }

    /**
     * Inicializa la validación del formulario
     */
    function initializeFormValidation() {
        const form = document.getElementById('ordenEditForm');
        
        if (!form) return;

        form.addEventListener('submit', function(e) {
            const detalles = document.querySelectorAll('[id^="detalle_"][id$="_diagnostico"], [id^="detalle_"][id$="_solucion"], [id^="detalle_"][id$="_recomendacion"]');
            let hayContenido = false;

            detalles.forEach(field => {
                if (field.value.trim()) {
                    hayContenido = true;
                }
            });

            if (!hayContenido) {
                const continuar = confirm('No has agregado ningún diagnóstico, solución o recomendación. ¿Deseas continuar de todas formas?');
                if (!continuar) {
                    e.preventDefault();
                }
            }
        });

        // Auto-resize de textareas
        const textareas = document.querySelectorAll('.modern-textarea');
        textareas.forEach(textarea => {
            textarea.addEventListener('input', function() {
                autoResizeTextarea(this);
            });
            
            // Ajustar altura inicial
            autoResizeTextarea(textarea);
        });
    }

    // Estilos para notificaciones (inyectar si no existen)
    if (!document.getElementById('modern-notification-styles')) {
        const style = document.createElement('style');
        style.id = 'modern-notification-styles';
        style.textContent = `
            .modern-notification {
                position: fixed;
                top: 20px;
                right: 20px;
                background: white;
                padding: 1rem 1.5rem;
                border-radius: 12px;
                box-shadow: 0 10px 25px rgba(0, 0, 0, 0.15);
                display: flex;
                align-items: center;
                gap: 0.75rem;
                font-size: 0.9375rem;
                font-weight: 500;
                z-index: 9999;
                opacity: 0;
                transform: translateX(400px);
                transition: all 0.3s cubic-bezier(0.68, -0.55, 0.265, 1.55);
            }
            
            .modern-notification.show {
                opacity: 1;
                transform: translateX(0);
            }
            
            .modern-notification--success {
                border-left: 4px solid #10b981;
                color: #065f46;
            }
            
            .modern-notification--success i {
                color: #10b981;
                font-size: 1.25rem;
            }
            
            .modern-notification--error {
                border-left: 4px solid #ef4444;
                color: #991b1b;
            }
            
            .modern-notification--error i {
                color: #ef4444;
                font-size: 1.25rem;
            }
            
            .modern-notification--info {
                border-left: 4px solid #3b82f6;
                color: #1e40af;
            }
            
            .modern-notification--info i {
                color: #3b82f6;
                font-size: 1.25rem;
            }
            
            @media (max-width: 768px) {
                .modern-notification {
                    right: 10px;
                    left: 10px;
                    top: 10px;
                }
            }
        `;
        document.head.appendChild(style);
    }

})();
