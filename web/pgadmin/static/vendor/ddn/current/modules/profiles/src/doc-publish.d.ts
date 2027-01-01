/**
 * doc.publish@1 (catalogue C129): the matrix, the lists and the checks of one conditional publication plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: topics (objects with x_publish required, for, variant and note), output profiles (containers with x_publish audiences, variants, policy and note) and references
 * (connectors, assoc, from one topic to another, with an optional link text). A topic is IN a profile when its audience list is empty or shares a word with the audiences of the profile AND its variant list is empty or
 * shares a word with the variants of the profile (words are compared ignoring capital letters and extra spaces). The only derived values are those matches, the counts of what is in, a required topic that a profile
 * would drop (an error: nothing is dropped silently) and a reference whose target is out of a profile whose source is in (unresolved: an error under the policy fail, a warning that names the dropped reference under
 * the policy omit). Nothing is built, published, sent, graded or certified; a reference is authored text and is never opened; an audience is only a word the author wrote and nothing is read from a person. The rules are
 * in standard/codex/DOC-PUBLISH-RULES.md.
 */
export declare const PUBLISH_TOPIC_KIND = "topic", PUBLISH_PROFILE_KIND = "profile", PUBLISH_REF_KIND = "ref";
/** The two policy words. */
export declare const PUBLISH_POLICIES: readonly string[];
/** At most this many profiles (columns of the matrix) and topics (rows) are drawn; a larger plan is an error and the rest is listed, not drawn. */
export declare const PUBLISH_MAX_PROFILES = 6, PUBLISH_MAX_TOPICS = 40;
/** The two fixed lines of the section "How this was computed". */
export declare const PUBLISH_RULE: readonly string[];
export interface PublishTopicInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly required?: unknown;
    readonly for?: unknown;
    readonly variant?: unknown;
    readonly note?: unknown;
    readonly members?: readonly string[];
}
export interface PublishProfileInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly audiences?: unknown;
    readonly variants?: unknown;
    readonly policy?: unknown;
    readonly note?: unknown;
    readonly members: readonly string[];
}
export interface PublishRefInput {
    readonly key: string;
    readonly from: string;
    readonly to: string;
    readonly kind?: unknown;
    readonly note?: unknown;
}
export type PublishCode = 'SBN-PUBLISH-KIND' | 'SBN-PUBLISH-TOPIC' | 'SBN-PUBLISH-PROFILE' | 'SBN-PUBLISH-REQUIRED' | 'SBN-PUBLISH-POLICY' | 'SBN-PUBLISH-WORDS' | 'SBN-PUBLISH-LINK' | 'SBN-PUBLISH-LOSS' | 'SBN-PUBLISH-UNRESOLVED' | 'SBN-PUBLISH-DUPLICATE' | 'SBN-PUBLISH-UNUSED' | 'SBN-PUBLISH-OUTSIDE' | 'SBN-PUBLISH-EMPTY' | 'SBN-PUBLISH-LIMIT';
/** `error` marks a wrong value; `incomplete` marks a missing one (a warning while drafting, an error in a review); any other issue is a warning. An issue with no key belongs to the whole view. */
export interface PublishIssue {
    readonly code: PublishCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
/** One block under the tables: a heading and its lines. */
export interface PublishSection {
    readonly title: string;
    readonly lines: readonly string[];
}
export interface PublishResult {
    /** The headers and the rows of the matrix of topics by profile, and of the table of the profiles. */
    readonly matrixHeaders: readonly string[];
    readonly matrix: readonly (readonly string[])[];
    readonly profileHeaders: readonly string[];
    readonly profileRows: readonly (readonly string[])[];
    /** One block for each profile drawn: the resolved topics, the required topics lost and the reference problems. */
    readonly resolved: readonly PublishSection[];
    readonly topicCount: number;
    readonly profileCount: number;
    readonly refCount: number;
    /** The lines of the lists under the tables, in the order written. */
    readonly references: readonly string[];
    readonly notes: readonly string[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly PublishIssue[];
}
/** "5 topics, 3 profiles, 3 references" ("1 topic", "1 profile", "1 reference"). */
export declare const publishCaption: (topics: number, profiles: number, refs: number) => string;
interface Word {
    readonly text: string;
    readonly id: string;
}
/** The words of a list written with ";" between them: trimmed, each run of white space made one space, in the order written; an empty word and a repeated word (ignoring capital letters) are reported and left out. */
export declare const publishWords: (v: unknown) => {
    words: Word[];
    empty: boolean;
    repeated: string[];
};
export declare function computePublish(profilesIn: readonly PublishProfileInput[], topicsIn: readonly PublishTopicInput[], refsIn: readonly PublishRefInput[]): PublishResult;
export {};
