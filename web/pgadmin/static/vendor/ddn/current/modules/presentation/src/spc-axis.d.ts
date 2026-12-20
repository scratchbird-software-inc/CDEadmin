/**
 * spc.chart@1 drawing helper: the vertical range of the individuals chart. The values can be negative and the range must cover every valid value and both limits,
 * so it is not the 0-based axis of the burndown chart. Rule (SPC-RULES.md, rendering-control-chart.md): lowest and highest are the extremes of the valid values and the
 * limits (0 and 1 when there is nothing); when they are equal the range is widened by 1 on each side; the step is the smallest of 1, 2 or 5 times a power of ten for
 * which the range, rounded down and up to whole steps, has at most 6 steps. The ticks are the multiples of the step from the lower end to the upper end.
 */
export declare function spcRange(lowest: number, highest: number): {
    lo: number;
    hi: number;
    step: number;
    ticks: number[];
};
