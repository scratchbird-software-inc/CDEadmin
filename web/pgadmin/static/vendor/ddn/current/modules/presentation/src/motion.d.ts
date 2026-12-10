import type { Json, Primitive } from '@ddn/types';
export declare const motionDefaults: {
    readonly marker: "circle";
    readonly size: 8;
    readonly rate: 1;
    readonly speed: 60;
    readonly pulse: "#244cb4";
    readonly pulsePeriod: 1.6;
};
/** The paint record for a connector's motion, or undefined when it does not move. */
export declare function motionPaint(properties: Json | undefined, stroke: string): Json | undefined;
/** Adds the motion record to a connector's route: its first open path (arrowheads are filled). */
export declare function withMotion(primitives: readonly Primitive[], properties: Json | undefined): readonly Primitive[];
