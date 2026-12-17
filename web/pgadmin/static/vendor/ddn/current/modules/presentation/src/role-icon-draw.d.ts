import type { Bounds, Primitive } from '@ddn/types';
/** The part of a role before its first dot is its family; a role without a dot belongs to `native`. The icons of a family are a module of their own. */
export declare const iconFamilyOf: (role: string) => string;
interface FamilyIcons {
    readonly ROLE_ICONS: Readonly<Record<string, string>>;
    readonly ICON_PATHS: Readonly<Record<string, readonly string[]>>;
}
/** Install the icons of a family. */
export declare function installRoleIcons(family: string, icons: FamilyIcons): void;
/** Load the icons of the families of these roles (every family when none are given) before projecting. A family already loaded costs nothing. */
export declare function loadRoleIcons(roles?: Iterable<string>): Promise<void>;
/** Scale a path by `s` and move it by (tx, ty). Absolute commands are moved, relative ones only scaled; arc radii are scaled and arc flags kept. */
export declare function transformPath(d: string, s: number, tx: number, ty: number): string;
/** The icon of an element role, drawn as an outline in the box (the 24 x 24 grid of the artwork is scaled to the shorter side of the box and centred). */
export declare function roleIcon(role: string, b: Bounds, color: string): Primitive[] | undefined;
export {};
