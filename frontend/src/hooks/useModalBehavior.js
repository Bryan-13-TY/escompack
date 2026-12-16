import { useEffect, useRef } from 'react';

// elementos que pueden recibir el foco dentro de una ventana
const FOCUSABLE = [
    'button:not([disabled])',
    '[href]',
    'input:not([disabled])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    '[tabindex]:not([tabindex="-1"])',
].join(', ');

/**
 * Hook con el comportamiento común de las ventanas modales:
 * - bloquea el scroll de la página mientras la ventana está abierta;
 * - pone el foco en `initialFocusRef` al abrir y lo devuelve al
 *   elemento que tenía el foco antes, al cerrar;
 * - Esc cierra la ventana y Tab no sale de `dialogRef`.
 * 
 * @param {function} onClose - Función callback que cierra la ventana.
 * @returns {{ dialogRef: React.RefObject, initialFocusRef: React.RefObject }}
 * @example
 * const { dialogRef, initialFocusRef } = useModalBehavior(onClose);
 */
export function useModalBehavior(onClose) {
    const dialogRef = useRef(null);
    const initialFocusRef = useRef(null);

    useEffect(() => {
        const previousFocus = document.activeElement;
        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        initialFocusRef.current?.focus();

        return () => {
            document.body.style.overflow = previousOverflow;
            previousFocus?.focus?.();
        };
    }, []);

    useEffect(() => {
        const handleKeyDown = (event) => {
            if (event.key === 'Escape') {
                onClose();
                return;
            }
            if (event.key !== 'Tab' || !dialogRef.current) return;

            const focusable = [...dialogRef.current.querySelectorAll(FOCUSABLE)];
            if (focusable.length === 0) return;
            const first = focusable[0];
            const last = focusable[focusable.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
            }
        };

        document.addEventListener('keydown', handleKeyDown);
        return () => document.removeEventListener('keydown', handleKeyDown);
    }, [onClose]);

    return { dialogRef, initialFocusRef };
}
