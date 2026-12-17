/** The loaders of the icons of each role family (a role's family is the part before its first dot; `native` when it has none). Small families share a module; each module is a chunk in the modular build. */
export declare const ROLE_ICON_FAMILIES: Readonly<Record<string, () => Promise<{
    readonly ROLE_ICONS: Readonly<Record<string, string>>;
    readonly ICON_PATHS: Readonly<Record<string, readonly string[]>>;
}>>>;
