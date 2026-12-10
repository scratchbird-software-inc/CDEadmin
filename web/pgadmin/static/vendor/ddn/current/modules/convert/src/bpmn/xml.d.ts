export interface XNode {
    /** Qualified name as written, e.g. "bpmn:task". */
    readonly name: string;
    /** Name without its prefix, e.g. "task". */
    readonly local: string;
    /** Attributes by qualified name as written (an unprefixed one keeps its plain name). */
    readonly attrs: Record<string, string>;
    readonly children: XNode[];
    /** The element's own text (text and CDATA between its children, joined). */
    text: string;
    /** Line of the start tag, counting from 1. */
    readonly line: number;
    parent?: XNode;
}
export interface XmlProblem {
    readonly line: number;
    readonly message: string;
}
export interface XmlResult {
    readonly root: XNode | undefined;
    /** Everything the reader could not read or had to ignore, with source lines. */
    readonly problems: XmlProblem[];
    /** A DOCTYPE or ENTITY declaration was seen (and ignored). */
    readonly doctype: boolean;
}
export declare const XML_LIMITS: {
    readonly bytes: 5000000;
    readonly depth: 100;
    readonly elements: 20000;
};
/** Decode the five predefined entities and numeric references; anything else stays as written. */
export declare function decodeEntities(text: string, bad?: (entity: string) => void): string;
export declare function parseXml(input: string): XmlResult;
/** The value of an attribute by its plain name (an unprefixed attribute). */
export declare const attr: (node: XNode, name: string) => string | undefined;
/** The children with this local name. */
export declare const kids: (node: XNode, local: string) => XNode[];
/** The first child with this local name. */
export declare const kid: (node: XNode, local: string) => XNode | undefined;
/** The text of an element with whitespace collapsed. */
export declare const textOf: (node: XNode | undefined) => string;
