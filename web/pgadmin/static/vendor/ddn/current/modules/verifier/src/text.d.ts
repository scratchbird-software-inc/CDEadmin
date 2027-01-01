import type { FileId, SourceSet, VerificationReport, Verifier, VerifyOptions } from '../../types/src/core.js';
export type TextInput = string | Readonly<Record<string, string>>;
export interface VerifyTextOptions extends Partial<VerifyOptions> {
    /** The verifier to use; by default the edition's profile packs. */
    readonly verifier?: Verifier;
}
/** One text becomes `main.sbnd`; with several files the entry is the first SBN file (not an SBNA/SBNN companion). */
export declare function createSourceSet(input: TextInput, entry?: FileId): SourceSet;
/** A verifyText bound to a default verifier, created on first use and then reused. */
export declare function verifyTextWith(defaultVerifier: () => Verifier): (input: TextInput, options?: VerifyTextOptions) => Promise<VerificationReport>;
