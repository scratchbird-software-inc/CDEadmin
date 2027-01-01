/**
 * bim.issues@1 (catalogue C155): the topics, comments, referenced components, viewpoints and attachments of one issue record in the form of a BCF issue list, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the topics (containers, in the order written) and what they hold (objects: comments, components, viewpoints and attachments). The derived values are only counts, the order of the comments
 * by their written time, the days from the date of `created` to the date of `due`, and the number of topics that name one component. Nothing is read from a BCF package, no geometry is read and no clash is found: this is the record of
 * the issues as written. The status, priority and type words are the author's. The rules are in standard/codex/BIM-ISSUES-RULES.md.
 */
export declare const BCF_MAX_TOPICS = 40;
export declare const BCF_MAX_ROWS = 200;
export declare const BCF_KINDS: readonly ["comment", "component", "viewpoint", "attachment"];
/** The fields each kind of item reads (the title is the text of a comment and the name of a component, and a label of a viewpoint and an attachment). A field of another kind is not read. */
export declare const BCF_FIELDS: Readonly<Record<'comment' | 'component' | 'viewpoint' | 'attachment', readonly string[]>>;
export type BcfKind = typeof BCF_KINDS[number];
export interface BcfTopicInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly status?: unknown;
    readonly priority?: unknown;
    readonly topicType?: unknown;
    readonly assignedTo?: unknown;
    readonly due?: unknown;
    readonly creator?: unknown;
    readonly created?: unknown;
    readonly members: readonly string[];
}
export interface BcfObjectInput {
    readonly key: string;
    readonly title: string;
    readonly kind?: unknown;
    readonly author?: unknown;
    readonly at?: unknown;
    readonly ifcGuid?: unknown;
    readonly snapshot?: unknown;
    readonly note?: unknown;
    readonly file?: unknown;
    readonly supported?: unknown;
    readonly reason?: unknown;
    readonly members?: readonly string[];
}
export type BcfCode = 'SBN-BCF-KIND' | 'SBN-BCF-TOPIC' | 'SBN-BCF-TIME' | 'SBN-BCF-COMMENT' | 'SBN-BCF-COMPONENT' | 'SBN-BCF-VIEWPOINT' | 'SBN-BCF-ATTACHMENT' | 'SBN-BCF-DUPLICATE' | 'SBN-BCF-OUTSIDE' | 'SBN-BCF-LIMIT' | 'SBN-BCF-EMPTY';
/** `error` marks a wrong value; `incomplete` marks something only missing (a warning while drafting, an error in a review). An issue with neither is a warning; one with no key belongs to the whole view. */
export interface BcfIssue {
    readonly code: BcfCode;
    readonly message: string;
    readonly key?: string | undefined;
    readonly error?: boolean | undefined;
    readonly incomplete?: boolean | undefined;
}
export interface BcfComment {
    readonly key: string;
    readonly no: number;
    readonly text: string;
    readonly author: string;
    readonly at: string;
    readonly sort: string;
}
export interface BcfComponent {
    readonly key: string;
    readonly no: number;
    readonly name: string;
    readonly guid: string;
    readonly topics: number;
}
export interface BcfViewpoint {
    readonly key: string;
    readonly no: number;
    readonly title: string;
    readonly snapshot: string;
    readonly note: string;
}
export interface BcfAttachment {
    readonly key: string;
    readonly no: number;
    readonly title: string;
    readonly file: string;
    readonly supported: string;
    readonly supportedWritten: string;
    readonly reason: string;
}
export interface BcfTopic {
    /** `no` is the number of the topic in the order written, from 1 (drawn T1, T2, ...). */
    readonly key: string;
    readonly no: number;
    readonly title: string;
    readonly status: string;
    readonly priority: string;
    readonly topicType: string;
    readonly assignedTo: string;
    readonly due: string;
    readonly creator: string;
    readonly created: string;
    /** Days from the date of created to the date of due (may be zero or negative); undefined when either is missing or is not a date. */
    readonly days: number | undefined;
    /** Whether the topic is drawn as a card: only the first BCF_MAX_TOPICS are; the items of every topic stand in the tables. */
    readonly drawn: boolean;
    readonly comments: readonly BcfComment[];
    readonly components: readonly BcfComponent[];
    readonly viewpoints: readonly BcfViewpoint[];
    readonly attachments: readonly BcfAttachment[];
}
/** A group of topics with one status (the words compared ignoring capital letters and extra spaces; the first spelling written names the group); the group of topics with no status comes last and has the label ''. */
export interface BcfGroup {
    readonly label: string;
    readonly topics: readonly number[];
}
export interface BcfThreadRow {
    readonly no: number;
    readonly comment: BcfComment;
}
export interface BcfResult {
    readonly topics: readonly BcfTopic[];
    readonly groups: readonly BcfGroup[];
    readonly commentCount: number;
    readonly componentCount: number;
    readonly viewpointCount: number;
    readonly attachmentCount: number;
    /** The rows of the four tables (every row of the topics drawn, over the limit of rows cut off at BCF_MAX_ROWS and the rest listed in notDrawn). */
    readonly thread: readonly BcfThreadRow[];
    readonly componentRows: readonly {
        no: number;
        component: BcfComponent;
    }[];
    readonly viewpointRows: readonly {
        no: number;
        viewpoint: BcfViewpoint;
    }[];
    readonly attachmentRows: readonly {
        no: number;
        attachment: BcfAttachment;
    }[];
    /** Every attachment whose supported word is no, in the order written. */
    readonly unsupported: readonly {
        no: number;
        attachment: BcfAttachment;
    }[];
    readonly notDrawn: readonly string[];
    readonly issues: readonly BcfIssue[];
}
/** What a topic holds: "7 comments, 5 components, 2 viewpoints, 2 attachments" ("1 comment", "1 component", "1 viewpoint", "1 attachment"). */
export declare const bcfHoldText: (c: number, k: number, v: number, a: number) => string;
/** "3 topics, 7 comments, 5 components, 2 viewpoints, 2 attachments" ("1 topic" when there is one). */
export declare const bcfCaption: (t: number, c: number, k: number, v: number, a: number) => string;
/** The words about the days from created to due: `14 days`, `1 day`, `-3 days`, `0 days`, or `not computed`. */
export declare const bcfDaysText: (days: number | undefined) => string;
/**
 * A time as written: `YYYY-MM-DD`, `YYYY-MM-DDThh:mm` or `YYYY-MM-DDThh:mm:ss`, with a real calendar date (year 1000 to 9999) and no zone. `sort` is the same time as `YYYY-MM-DDThh:mm:ss` (a missing time of day is 00:00:00), so times are
 * ordered as text; `day` is the number of days from 1970-01-01 to the date. Undefined when the text does not read.
 */
export declare function parseBcfTime(written: string): {
    sort: string;
    day: number;
} | undefined;
/** An IFC GUID as BCF writes it: exactly 22 characters from 0-9, A-Z, a-z, _ and $. Only the length and the alphabet are checked. */
export declare const isBcfGuid: (t: string) => boolean;
export declare function computeBcf(topicsIn: readonly BcfTopicInput[], objectsIn: readonly BcfObjectInput[]): BcfResult;
