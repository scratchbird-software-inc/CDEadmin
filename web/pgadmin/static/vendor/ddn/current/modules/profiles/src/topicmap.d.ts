/**
 * doc.topicmap@1 (catalogue C128): the topics, the maps, the composed outline of one root map, the reuse counts, the cycles and the checks of one topic map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: maps (containers with x_topicmap id and note), topics (objects with x_topicmap id, body and note), inclusions (assoc connectors with x_topicmap kind include and an integer order)
 * and cross-references (assoc connectors with x_topicmap kind xref and a link text), and one view option (root). The outline is the order the author gave; the only derived values are counts, the numbers of the outline and
 * the cycles found by following the includes. Nothing is published, converted or run: a topic map is a document structure, and the picture does not say DITA. The rules are in standard/codex/TOPICMAP-RULES.md.
 */
export declare const TOPICMAP_MAP_KIND = "map", TOPICMAP_TOPIC_KIND = "topic", TOPICMAP_INCLUDE_KIND = "include", TOPICMAP_XREF_KIND = "xref";
/** At most this many topics and maps are read (the others are listed, not read); the outline numbers have at most this many parts (a map at that depth is not expanded). */
export declare const TOPICMAP_MAX_TOPICS = 120, TOPICMAP_MAX_MAPS = 30, TOPICMAP_MAX_DEPTH = 6;
export interface TopicmapMapInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface TopicmapTopicInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly id?: unknown;
    readonly body?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface TopicmapLinkInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly order?: unknown;
    readonly link?: unknown;
    readonly note?: unknown;
}
export interface TopicmapOptions {
    readonly root?: unknown;
}
export type TopicmapCode = 'SBN-TOPICMAP-KIND' | 'SBN-TOPICMAP-TITLE' | 'SBN-TOPICMAP-ID' | 'SBN-TOPICMAP-BODY' | 'SBN-TOPICMAP-INCLUDE' | 'SBN-TOPICMAP-ORDER' | 'SBN-TOPICMAP-XREF' | 'SBN-TOPICMAP-DUPLICATE' | 'SBN-TOPICMAP-CYCLE' | 'SBN-TOPICMAP-ROOT' | 'SBN-TOPICMAP-UNUSED' | 'SBN-TOPICMAP-TARGET' | 'SBN-TOPICMAP-LIMIT' | 'SBN-TOPICMAP-OUTSIDE' | 'SBN-TOPICMAP-EMPTY';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface TopicmapIssue {
    readonly code: TopicmapCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
/** One cross-reference chip under a topic: the link text, the title of its target and where the target is in the outline ('' when it is not in the outline). */
export interface TopicmapChip {
    readonly link: string;
    readonly target: string;
    readonly where: string;
}
/**
 * One line of the outline. `root` is the chosen map, `map` and `topic` are shown in full where they are first reached, `reuse` is an element reached again (`first` is where it was shown),
 * `cycle` is a map that is already above on the same path (not followed) and `limit` says that the map above it is not expanded.
 */
export interface TopicmapLine {
    readonly kind: 'root' | 'map' | 'topic' | 'reuse' | 'cycle' | 'limit';
    readonly number: string;
    readonly depth: number;
    readonly title: string;
    readonly id: string;
    readonly body: string;
    /** The number of other maps that include it (0 when it stands in one map only). */
    readonly alsoIn: number;
    readonly first: string;
    readonly chips: readonly TopicmapChip[];
}
export interface TopicmapResult {
    readonly topics: number;
    readonly maps: number;
    readonly includes: number;
    readonly xrefs: number;
    readonly rootTitle: string;
    readonly rootId: string;
    readonly outline: readonly TopicmapLine[];
    /** Topics shown in full in the outline, and reuse lines. */
    readonly shown: number;
    readonly reused: number;
    /** Each cycle as one line: `A includes B includes A`. */
    readonly cycles: readonly string[];
    /** The rows of the two tables: map, order, included, kind; and topic, id, maps, used in. */
    readonly orderRows: readonly (readonly string[])[];
    readonly reuseRows: readonly (readonly string[])[];
    /** The lines of the lists under the tables, in the order written. */
    readonly unreached: readonly string[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly TopicmapIssue[];
}
/** An id word: a letter or a digit, then letters, digits, points, hyphens or underscores, at most 40 characters. */
export declare const topicmapIdWord: (v: unknown) => boolean;
/** An order: a whole number from 1 to 9999, written as a number or as a text of at most 4 digits; undefined otherwise. */
export declare const topicmapOrder: (v: unknown) => number | undefined;
/** "5 topics, 3 maps, 7 includes, 2 cross-references" ("1 topic", "1 map", "1 include", "1 cross-reference"). */
export declare const topicmapCaption: (topics: number, maps: number, includes: number, xrefs: number) => string;
/** The sentence under the heading of the outline. */
export declare const TOPICMAP_HOW = "How this was computed: the outline follows the includes of the root map in the order of their order numbers, equal numbers in the order written. A topic is shown in full where it is first reached and later as a reuse line. \"Also in n maps\" counts the other maps that include it. Every number is a count.";
export declare function computeTopicmap(mapsIn: readonly TopicmapMapInput[], topicsIn: readonly TopicmapTopicInput[], linksIn: readonly TopicmapLinkInput[], options: TopicmapOptions): TopicmapResult;
