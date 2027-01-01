/**
 * role.resp@1 (catalogue C119): the table, the counts, the lists and the checks of one role and responsibility record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: roles (containers with x_role purpose and note), responsibilities (objects with x_role decision, process, asset and note) and the assignments, which are connectors
 * (assoc) from a role to a responsibility that carry one RACI letter (R, A, C or I) and an optional note. A record states what was written: the only derived values are the counts (of roles, responsibilities and
 * assignments, of the letters each role holds, of the responsibilities each role holds) and three plain checks on a responsibility: "no A", "2 A" (or any other number of roles holding A) and "no R". Nothing judges a
 * person, a role or a design, and no two relations are treated as one: each assignment keeps its own letter. The rules are in standard/codex/ROLE-RESP-RULES.md.
 */
export declare const ROLE_KIND = "role", RESPONSIBILITY_KIND = "responsibility", ASSIGN_KIND = "assign";
/** The four letters, in the order a cell and a count draw them. */
export declare const ROLE_LETTERS: readonly string[];
/** The four fixed decision-right words. */
export declare const ROLE_DECISIONS: readonly string[];
/** At most this many roles and responsibilities are drawn; a larger record is an error and the rest is listed, not drawn. */
export declare const ROLE_MAX_ROLES = 12, ROLE_MAX_RESPONSIBILITIES = 40;
export interface RoleInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly purpose?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface ResponsibilityInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly decision?: unknown;
    readonly process?: unknown;
    readonly asset?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface AssignInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly raci?: unknown;
    readonly note?: unknown;
}
export type RoleCode = 'SBN-ROLE-KIND' | 'SBN-ROLE-ROLE' | 'SBN-ROLE-RESPONSIBILITY' | 'SBN-ROLE-DECISION' | 'SBN-ROLE-LINK' | 'SBN-ROLE-DUPLICATE' | 'SBN-ROLE-RACI' | 'SBN-ROLE-OUTSIDE' | 'SBN-ROLE-EMPTY' | 'SBN-ROLE-LIMIT';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface RoleIssue {
    readonly code: RoleCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface RoleColumn {
    readonly key: string;
    readonly title: string;
    readonly purpose: string;
    readonly cards: readonly RoleCard[];
}
/** One card of a role column: the responsibility, the letters the role holds on it (in the order R A C I) and the decision word. */
export interface RoleCard {
    readonly title: string;
    readonly letters: string;
    readonly decision: string;
}
export interface RoleRow {
    readonly title: string;
    readonly decision: string;
    readonly cells: readonly string[];
    readonly checks: string;
}
export interface RoleCount {
    readonly title: string;
    readonly counts: readonly number[];
    readonly held: number;
}
export interface RoleResult {
    readonly roles: readonly RoleColumn[];
    readonly rows: readonly RoleRow[];
    readonly counts: readonly RoleCount[];
    readonly roleCount: number;
    readonly responsibilityCount: number;
    readonly assignmentCount: number;
    /** The lines of the lists under the tables, in the order written. */
    readonly references: readonly string[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly RoleIssue[];
}
/** "3 roles, 4 responsibilities, 10 assignments" ("1 role", "1 responsibility", "1 assignment"). */
export declare const roleCaption: (roles: number, responsibilities: number, assignments: number) => string;
/** The checks of one responsibility from the number of roles that hold A and the number that hold R: "no A" or "n A" (n above 1), then "no R". */
export declare const roleChecks: (holdA: number, holdR: number) => string[];
export declare function computeRoleResp(rolesIn: readonly RoleInput[], respIn: readonly ResponsibilityInput[], linksIn: readonly AssignInput[]): RoleResult;
