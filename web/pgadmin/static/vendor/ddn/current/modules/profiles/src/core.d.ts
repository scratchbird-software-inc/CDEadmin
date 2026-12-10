import type { Diagnostic, Json, ProfileDescriptor, Ref } from '../../types/src/core.js';
import { codex } from './schema-core.js';
export declare const contractVersion = "ddn-next-1";
export declare const standardCommandIds: readonly string[];
export declare const completeProfileIds: readonly string[];
export declare const nativeProfileIds: readonly string[];
export declare function freezeProfileData<T>(v: T): T;
type CatalogueProfile = (typeof codex.profiles)[string];
/** External context reuses a profile contract without duplicating its catalogue data. */
export declare function getProfile(id: string): CatalogueProfile | undefined;
export declare function knownProfile(id: string): {
    id: string;
    method: string;
    projection: string;
    label: string;
    lineage: string[];
    derivation: string[];
    implicit?: {
        element?: string;
        relation?: string;
    };
    nested?: Record<string, string>;
} | undefined;
export declare function roleDescriptor(role: string, category?: string): import("./schema-core.js").RoleDescriptor | undefined;
export declare function coreDescriptor(id: string): {
    payload: number;
    complete: number;
    render: Record<string, Json>;
} | undefined;
export declare function coreTypeDescriptor(name: string, category?: string): {
    category: string;
    schema: number;
    core: string;
} | undefined;
export declare function profileDescriptor(id: string): ProfileDescriptor | undefined;
export interface IndexedRecord {
    file: string;
    owner: string;
    record: Record<string, Json>;
    ref: Ref;
    collection: string;
    index: number;
    path?: string;
}
export interface FileDocument {
    location: string;
    document: Record<string, Json>;
}
export declare function bundleFiles(normalized: Json): FileDocument[];
export declare function indexRecords(normalized: Json): IndexedRecord[];
export declare function resolveRecord(records: readonly IndexedRecord[], file: string, reference: Json | Ref | undefined): IndexedRecord | undefined;
/** Membership ownership is distinct from arbitrary inbound references. */
export declare function enclosingDefinitions(records: readonly IndexedRecord[], target: IndexedRecord): IndexedRecord[];
export declare function normalizedReference(value: Json | undefined): value is Record<string, Json>;
export declare function safeLocation(from: string, target: string): string | undefined;
/** A contract role list admits a role when it names it, or when it is the wildcard `*` (any element or member). */
export declare function contractAdmits(roles: readonly string[], role: string): boolean;
/**
 * The roles an endpoint presents to a relation contract, most specific first.
 * A member endpoint presents the member's own role and its owner's role (a
 * contract written for the owner, such as UML delegation to a port, still
 * applies); a dataset column presents `field`; a whole dataset presents
 * `dataset`; otherwise the owning definition's role.
 */
export declare function endpointRoles(records: readonly IndexedRecord[], file: string, end: Record<string, Json> | undefined, owner: IndexedRecord): string[];
/**
 * Relations declared outside every view are file-level content of the main
 * workarea. They are checked against the native ddn@1 relation contracts,
 * with the same arity, self, endpoint-role and member checks a view applies.
 */
export declare function fileLevelRelationDiagnostics(records: readonly IndexedRecord[]): Diagnostic[];
export declare function nativeProfileDiagnostics(normalized: Json, view: IndexedRecord, records: readonly IndexedRecord[], review?: boolean): Diagnostic[];
/**
 * A selection filter key: an authored definition property, or a role-specific
 * content/properties/metadata path. The native viewer does not load the
 * property table; there every key is accepted and the verifier, which always
 * has the table, reports unknown keys.
 */
export declare function knownSelectionKey(key: string): boolean;
/**
 * The items a view shows, in the order the verifier and renderer use: its
 * appearances and sources, its rule's items, its explicit includes, minus its
 * excludes; then connectors between the shown items (selection.relations).
 */
export declare function selectedItems(view: IndexedRecord, records: readonly IndexedRecord[], relationRoles: readonly string[]): {
    selected: Map<string, IndexedRecord>;
    diagnostics: Diagnostic[];
};
/** Diagram types whose renderer draws continuation markers (item 1.14): two-ended graph connectors. */
export declare function supportsContinuations(profileId: string): boolean;
/** DDN-CONTINUE-UNSUPPORTED and DDN-CONTINUE-TARGET warnings for one view. */
export declare function continuationDiagnostics(view: IndexedRecord, records: readonly IndexedRecord[], profileId: string): Diagnostic[];
export {};
