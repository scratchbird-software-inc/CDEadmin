import { num, object, str } from './model.js';
export const motionDefaults = { marker: 'circle', size: 8, rate: 1, speed: 60, pulse: '#244cb4', pulsePeriod: 1.6 };
/** The paint record for a connector's motion, or undefined when it does not move. */
export function motionPaint(properties, stroke) {
    const p = object(properties), kind = str(p.motion);
    if (kind !== 'flow' && kind !== 'pulse')
        return undefined;
    const marker = ['circle', 'square', 'rect'].includes(str(p.marker)) ? str(p.marker) : motionDefaults.marker;
    return {
        kind, marker,
        size: Math.min(128, Math.max(0.01, num(p.marker_size, motionDefaults.size))),
        rate: Math.min(32, Math.max(1, Math.round(num(p.rate, motionDefaults.rate)))),
        speed: Math.min(10000, Math.max(0.01, num(p.speed, motionDefaults.speed))),
        color: str(p.marker_color, stroke),
        pulse: str(p.pulse_color, motionDefaults.pulse),
    };
}
/** Adds the motion record to a connector's route: its first open path (arrowheads are filled). */
export function withMotion(primitives, properties) {
    const route = primitives.findIndex(p => p.kind === 'path' && (p.paint.fill === 'none' || p.paint.fill === undefined));
    if (route < 0)
        return primitives;
    const path = primitives[route];
    const motion = motionPaint(properties, str(path.paint.stroke, '#64748b'));
    if (!motion)
        return primitives;
    return primitives.map((p, i) => i === route ? { ...path, paint: { ...path.paint, 'ddn-motion': motion } } : p);
}
//# sourceMappingURL=motion.js.map