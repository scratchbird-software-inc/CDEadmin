/**
 * stock.flow@1 (catalogue C149): the model, the checks and the bounded simulation of one stock-and-flow diagram, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: stocks (an initial number and a unit), clouds (outside sources and sinks), auxiliaries (a formula) and constants (a number), all objects with a kind,
 * and flows (assoc connectors from one stock or cloud to another, each with a rate expression), and the view options step, horizon and report_every. A flow takes its rate out of the stock at its
 * start and puts it into the stock at its end; a cloud holds no value. The simulation is fixed-step RK4 over the explicit equations d(stock)/dt = (rates in) - (rates out), at most 10,000 steps,
 * and it only runs when nothing is missing or wrong. It claims nothing about the real system. The rules are in standard/codex/STOCK-FLOW-RULES.md.
 */
export declare const STOCKFLOW_KINDS: readonly ["stock", "cloud", "auxiliary", "constant"];
export declare const STOCKFLOW_MAX_STEPS = 10000, STOCKFLOW_MAX_ROWS = 200, STOCKFLOW_MAX_POINTS = 200, STOCKFLOW_TABLE_TARGET = 10;
export type StockFlowKind = (typeof STOCKFLOW_KINDS)[number];
export interface StockFlowNodeInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly symbol?: unknown;
    readonly initial?: unknown;
    readonly value?: unknown;
    readonly formula?: unknown;
    readonly unit?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface StockFlowFlowInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly rate?: unknown;
    readonly name?: unknown;
    readonly unit?: unknown;
    readonly note?: unknown;
}
export interface StockFlowOptions {
    readonly step?: unknown;
    readonly horizon?: unknown;
    readonly reportEvery?: unknown;
}
export type StockFlowCode = 'SBN-STOCKFLOW-KIND' | 'SBN-STOCKFLOW-SYMBOL' | 'SBN-STOCKFLOW-VALUE' | 'SBN-STOCKFLOW-EXPRESSION' | 'SBN-STOCKFLOW-CYCLE' | 'SBN-STOCKFLOW-FLOW' | 'SBN-STOCKFLOW-UNIT' | 'SBN-STOCKFLOW-OPTION' | 'SBN-STOCKFLOW-SIMULATION' | 'SBN-STOCKFLOW-OUTSIDE' | 'SBN-STOCKFLOW-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface StockFlowIssue {
    readonly code: StockFlowCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface StockFlowNode {
    readonly key: string;
    readonly kind: StockFlowKind;
    readonly title: string;
    readonly symbol: string;
    readonly unit: string;
    readonly note: string;
    readonly initial: number | undefined;
    readonly value: number | undefined;
    readonly formula: string;
    readonly extras: readonly string[];
}
export interface StockFlowFlow {
    readonly key: string;
    readonly from: number;
    readonly to: number;
    readonly name: string;
    readonly unit: string;
    readonly rate: string;
    readonly note: string;
}
export interface StockFlowSeries {
    readonly node: number;
    readonly points: readonly (readonly [number, number])[];
    readonly min: number;
    readonly max: number;
}
export interface StockFlowSimulation {
    readonly n: number;
    readonly step: number;
    readonly horizon: number;
    readonly every: number;
    /** The reported rows: the step number, the time and the value of each stock (in the order of `stocks`), all as text with 6 significant digits. */
    readonly rows: readonly {
        readonly step: number;
        readonly time: string;
        readonly values: readonly string[];
    }[];
    readonly series: readonly StockFlowSeries[];
}
export interface StockFlowResult {
    readonly nodes: readonly StockFlowNode[];
    readonly flows: readonly StockFlowFlow[];
    readonly stocks: readonly number[];
    readonly simulation: StockFlowSimulation | undefined;
    /** The reasons why nothing was simulated (empty when it was). */
    readonly notSimulated: readonly string[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly StockFlowIssue[];
}
/** A number written as text: an optional minus, digits, an optional decimal part and an optional exponent. */
export declare const stockFlowRead: (v: unknown) => number | undefined;
/** "simulated, RK4, step 0.5, horizon 10, 20 steps". */
export declare const stockFlowCaption: (step: number, horizon: number, n: number) => string;
/** The steps a plot is drawn from: 0, k, 2k... and the last step n, with the smallest k that gives at most 200 points. */
export declare function stockFlowPlotSteps(n: number): number[];
/** The steps a table reports: 0, e, 2e... and the last step n. */
export declare function stockFlowReportSteps(n: number, every: number): number[];
/** The default for report_every: the smallest whole number of steps that gives at most about ten intervals. */
export declare const stockFlowDefaultEvery: (n: number) => number;
export declare function computeStockFlow(nodesIn: readonly StockFlowNodeInput[], flowsIn: readonly StockFlowFlowInput[], options?: StockFlowOptions): StockFlowResult;
