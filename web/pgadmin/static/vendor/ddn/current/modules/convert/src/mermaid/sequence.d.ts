import { Notes, type ConversionResult, type Line } from '../common.js';
/** A lifeline: `role` is the DDN element role ("object", "uml.actor", …); `activations` run between two messages. */
export interface Participant {
    id: string;
    title: string;
    role: string;
    line: number;
    activations?: {
        from: Message;
        to?: Message;
    }[];
}
/** `gate` marks a message from/to outside the diagram, `seq` its automatic number, `reply` a `return`; `before` is comment text written just before it. */
export interface Message {
    from: string;
    to: string;
    text: string;
    sort: string;
    line: number;
    name?: string;
    gate?: 'source' | 'target';
    seq?: string;
    reply?: boolean;
    before?: string[];
}
export interface Operand {
    guard?: string;
    messages: Message[];
    fragments: Fragment[];
}
export interface Fragment {
    operator: string;
    operands: Operand[];
    line: number;
}
/** What a sequence diagram says, whatever notation it came from; `writeSequence` turns it into DDN. */
export interface SequenceModel {
    participants: Map<string, Participant>;
    messages: Message[];
    comments: string[];
    root: Operand;
    trailing?: string[];
}
export declare function sequence(lines: Line[], title: string | undefined, notes: Notes): ConversionResult;
/** Write a sequence model as DDN (uml.sequence@2): lifelines, messages in order, combined fragments on their first message. */
export declare function writeSequence(model: SequenceModel, title: string | undefined, notes: Notes, profile: string, diagram: string): ConversionResult;
