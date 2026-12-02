/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Renders the tree of modules/bi/markdown.js with React elements (docs/ANALYTICS_MODULE.md AN-DASH-07). No string is ever interpreted as markup,
 * so a text card cannot inject HTML; links are only the http, https and mailto addresses the parser kept, and open in a new tab without a referrer.
 */

import PropTypes from 'prop-types';
import {parseMarkdown} from '../bi/markdown';

function Inline({nodes}) {
  return nodes.map((n, i) => {
    if (n.type === 'strong') return <strong key={i}><Inline nodes={n.children} /></strong>;
    if (n.type === 'em') return <em key={i}><Inline nodes={n.children} /></em>;
    if (n.type === 'code') return <code key={i}>{n.value}</code>;
    if (n.type === 'link') return <a key={i} href={n.href} target="_blank" rel="noopener noreferrer"><Inline nodes={n.children} /></a>;
    return <span key={i}>{n.value}</span>;
  });
}
Inline.propTypes = {nodes: PropTypes.array.isRequired};

export function MarkdownView({text}) {
  const blocks = parseMarkdown(text);
  return (
    <div className="sr-markdown" style={{fontSize: '0.875rem', overflowWrap: 'anywhere'}}>
      {blocks.map((b, i) => {
        if (b.type === 'heading') { const H = `h${Math.min(6, b.level)}`; return <H key={i} style={{margin: '0.25em 0'}}><Inline nodes={b.children} /></H>; }
        if (b.type === 'list') {
          const List = b.ordered ? 'ol' : 'ul';
          return <List key={i} style={{margin: '0.25em 0', paddingLeft: '1.5em'}}>{b.items.map((item, j) => <li key={j}><Inline nodes={item} /></li>)}</List>;
        }
        if (b.type === 'quote') return <blockquote key={i} style={{margin: '0.25em 0', paddingLeft: '0.75em', borderLeft: '3px solid var(--sr-border-subtle)'}}><Inline nodes={b.children} /></blockquote>;
        if (b.type === 'code') return <pre key={i} style={{margin: '0.25em 0', whiteSpace: 'pre-wrap'}}><code>{b.value}</code></pre>;
        if (b.type === 'rule') return <hr key={i} />;
        return <p key={i} style={{margin: '0.25em 0'}}><Inline nodes={b.children} /></p>;
      })}
    </div>
  );
}
MarkdownView.propTypes = {text: PropTypes.string};
