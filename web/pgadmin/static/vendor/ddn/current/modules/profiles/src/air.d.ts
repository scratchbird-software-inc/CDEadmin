/**
 * air.risk@1 (catalogue C106): the stages, the stakeholders, the risks, the counts and the checks of one AI risk assessment record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options air_system, air_purpose and air_stages (the lifecycle stage names separated by semicolons) and the objects with x_air (kind, interest, stakeholders, stage,
 * framework, evaluation, response, action, status, note). The record only writes down what was written: it never judges a system safe, fair or legally compliant, never assigns a risk score, never supplies or validates the
 * catalogue of any framework and never says that the list of risks is complete. The only derived values are the risk numbers and the caption. The rules are in standard/codex/AIR-RULES.md.
 */
export declare const AIR_RESPONSES: readonly ["mitigate", "accept", "transfer", "avoid", "monitor"];
export declare const AIR_STATUSES: readonly ["open", "in progress", "done"];
export interface AirInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly interest?: unknown;
    readonly stakeholders?: unknown;
    readonly stage?: unknown;
    readonly framework?: unknown;
    readonly evaluation?: unknown;
    readonly response?: unknown;
    readonly action?: unknown;
    readonly status?: unknown;
    readonly note?: unknown;
}
export type AirCode = 'DDN-AIR-SYSTEM' | 'DDN-AIR-KIND' | 'DDN-AIR-RESPONSE' | 'DDN-AIR-STAKEHOLDER' | 'DDN-AIR-STAGE' | 'DDN-AIR-STAGES' | 'DDN-AIR-EVALUATION' | 'DDN-AIR-ACTION' | 'DDN-AIR-STATUS' | 'DDN-AIR-DUPLICATE' | 'DDN-AIR-EMPTY';
/** `incomplete` marks something that is only missing (the system, the purpose, a response): a warning while the file is a draft, an error in a review. `error` marks a wrong value: always an error. An issue with no key belongs to the whole view. */
export interface AirIssue {
    readonly code: AirCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly incomplete?: boolean | undefined;
    readonly error?: boolean | undefined;
}
export interface AirStakeholder {
    readonly key: string;
    readonly title: string;
    readonly interest: string;
}
export interface AirRisk {
    readonly key: string;
    readonly number: number;
    readonly title: string;
    /** The stakeholder names as written in the risk, in order. */
    readonly stakeholders: readonly string[];
    readonly stage: string;
    readonly framework: string;
    readonly evaluation: string;
    /** The response as written ('' when none); `known` says whether it is one of the five words. */
    readonly response: string;
    readonly known: boolean;
    readonly action: string;
    readonly status: string;
    readonly note: string;
}
export interface AirResult {
    readonly stages: readonly string[];
    readonly stakeholders: readonly AirStakeholder[];
    readonly risks: readonly AirRisk[];
    readonly counts: Readonly<Record<(typeof AIR_RESPONSES)[number], number>>;
    readonly issues: readonly AirIssue[];
}
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export declare const airSame: (text: string) => string;
/** A list: split at every semicolon, each item trimmed, empty items dropped. */
export declare const airList: (value: unknown) => string[];
export declare function computeAir(inputs: readonly AirInput[], system: unknown, purpose: unknown, stagesText: unknown): AirResult;
/** "8 risks: 3 mitigate, 2 accept, 1 transfer, 1 avoid, 1 monitor; 4 stakeholders": zero counts are left out of the list, "1 risk", "1 stakeholder"; a risk with a missing or unknown response is in the first number only. */
export declare function airCaption(result: AirResult): string;
