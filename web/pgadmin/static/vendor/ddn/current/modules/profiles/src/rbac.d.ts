export declare const RBAC_KINDS: readonly ["role", "resource", "grant"];
export declare const RBAC_ACTIONS: readonly ["read", "write", "delete", "admin", "approve", "none"];
export declare const RBAC_EFFECTS: readonly ["allow", "deny"];
export interface RbacInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly holders?: unknown;
    readonly inherits?: unknown;
    readonly role?: unknown;
    readonly resource?: unknown;
    readonly actions?: unknown;
    readonly effect?: unknown;
    readonly note?: unknown;
}
export type RbacCode = 'DDN-RBAC-RECORD' | 'DDN-RBAC-KIND' | 'DDN-RBAC-ACTION' | 'DDN-RBAC-EFFECT' | 'DDN-RBAC-ROLE' | 'DDN-RBAC-RESOURCE' | 'DDN-RBAC-INHERIT' | 'DDN-RBAC-CONFLICT' | 'DDN-RBAC-DUPLICATE' | 'DDN-RBAC-HOLDERS' | 'DDN-RBAC-EMPTY';
/** `incomplete` marks something that is only missing (the record name, a kind): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface RbacIssue {
    readonly code: RbacCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
/** `inherits` holds the matched role title, or the item as written when nothing matches. */
export interface RbacRole {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly holders: readonly string[];
    readonly inherits: readonly string[];
    readonly note: string;
}
export interface RbacResource {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    readonly id: string;
    readonly note: string;
}
/** `role` and `resource` are the texts as written; `at` is the index of the matched role or resource, or -1; `effect` is the word as written (allow when missing). */
export interface RbacGrant {
    readonly key: string;
    readonly title: string;
    readonly role: string;
    readonly resource: string;
    readonly actions: readonly string[];
    readonly effect: string;
    readonly note: string;
    readonly roleAt: number;
    readonly resourceAt: number;
}
export interface RbacResult {
    readonly record: string;
    readonly scope: string;
    readonly roles: readonly RbacRole[];
    readonly resources: readonly RbacResource[];
    readonly grants: readonly RbacGrant[];
    readonly others: readonly {
        readonly key: string;
        readonly title: string;
        readonly kind: string;
    }[];
    readonly allow: number;
    readonly deny: number;
    readonly holders: number;
    readonly problems: readonly RbacIssue[];
}
export declare function computeRbac(inputs: readonly RbacInput[], options: {
    readonly record?: unknown;
    readonly scope?: unknown;
}): RbacResult;
/** "5 roles, 5 resources, 12 grants: 9 allow, 3 deny; 7 holders written": the singular words for one ("1 role", "1 resource", "1 grant", "1 holder written"); both counts of the effects are always written. */
export declare function rbacCaption(r: RbacResult): string;
