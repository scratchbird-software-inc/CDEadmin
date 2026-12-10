import './messages-ui-en.js';
export declare function statusHint(state: string): string;
export declare function installStatusHint(surface: SVGSVGElement, overlays: HTMLElement, id: string): {
    hide: () => void;
    destroy(): void;
};
