/**
 * scenario.calc@1 (catalogue C150): the inputs, the calculations, the named scenarios, the parameter sweeps and the observed values of one scenario calculation, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: inputs (objects with a name and a number), calculations (objects with a name and a formula in the built-in expression language of expression.ts), scenarios
 * (containers that hold overrides of inputs and observed values), sweeps (objects: one input from a to b, at most 200 points) and observed values (a number written with the name of the tool that produced it).
 * It computes with the built-in expression language only, states the values it used, and never trusts an observed value or feeds it back: the difference drawn next to a computed value is only
 * observed minus computed. It is no optimiser, no Monte Carlo and no calculator of any other tool. The rules are in standard/codex/SCENARIO-CALC-RULES.md.
 */
export declare const SCENARIO_MAX_POINTS = 200;
export interface ScenarioContainerInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface ScenarioObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly name?: unknown;
    readonly formula?: unknown;
    readonly value?: unknown;
    readonly unit?: unknown;
    readonly note?: unknown;
    readonly input?: unknown;
    readonly from?: unknown;
    readonly to?: unknown;
    readonly step?: unknown;
    readonly points?: unknown;
    readonly calc?: unknown;
    readonly tool?: unknown;
    readonly plot?: unknown;
    readonly members?: readonly string[];
}
export type ScenarioCode = 'SBN-SCENARIO-KIND' | 'SBN-SCENARIO-INPUT' | 'SBN-SCENARIO-CALC' | 'SBN-SCENARIO-EVAL' | 'SBN-SCENARIO-SCENARIO' | 'SBN-SCENARIO-OVERRIDE' | 'SBN-SCENARIO-SWEEP' | 'SBN-SCENARIO-OBSERVED' | 'SBN-SCENARIO-OUTSIDE' | 'SBN-SCENARIO-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface ScenarioIssue {
    readonly code: ScenarioCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface ScenarioInput {
    readonly key: string;
    readonly name: string;
    readonly label: string;
    readonly written: string;
    readonly value: number;
    readonly unit: string;
}
export interface ScenarioCalc {
    readonly key: string;
    readonly name: string;
    readonly label: string;
    readonly formula: string;
    readonly unit: string;
}
export interface ScenarioObserved {
    readonly written: string;
    readonly tool: string;
    readonly difference: string;
}
/** One column of the inputs and results tables: the base values, then one for each scenario in the order written. `used[i]` is the written value of input i in this column and `set[i]` whether the scenario set it. `cells[c]` is the text of calculation c ('n/a' when it was not computed). */
export interface ScenarioColumn {
    readonly title: string;
    readonly base: boolean;
    readonly used: readonly string[];
    readonly set: readonly boolean[];
    readonly cells: readonly string[];
    readonly observed: readonly (ScenarioObserved | undefined)[];
}
export interface ScenarioSweep {
    readonly key: string;
    readonly heading: string;
    readonly input: string;
    readonly xs: readonly string[];
    readonly columns: readonly string[];
    readonly rows: readonly (readonly string[])[];
    /** The plotted calculation (its name and unit) and the numbers: x for every point, y for every point (undefined where it was not computed). */
    readonly plotName: string;
    readonly plotX: readonly number[];
    readonly plotY: readonly (number | undefined)[];
    readonly xName: string;
}
export interface ScenarioResult {
    readonly inputs: readonly ScenarioInput[];
    readonly calcs: readonly ScenarioCalc[];
    readonly columns: readonly ScenarioColumn[];
    readonly sweeps: readonly ScenarioSweep[];
    readonly scenarios: number;
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly ScenarioIssue[];
}
/** "2 inputs, 3 calculations, 2 scenarios" ("1 input", "1 calculation", "1 scenario"); the base column is not a scenario. */
export declare const scenarioCaption: (i: number, c: number, s: number) => string;
/** The sign in front of a difference: plus for more, the minus of formatNumber for less, nothing for zero. */
export declare const scenarioDifference: (observed: number, computed: number) => string;
export declare function computeScenarioCalc(containersIn: readonly ScenarioContainerInput[], objectsIn: readonly ScenarioObjectInput[]): ScenarioResult;
