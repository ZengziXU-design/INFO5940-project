"""Presentation for the local Streamlit planner, including its offline type stack."""

APP_CSS = """
<style>
[data-testid="stAppViewContainer"] {
    --cc-ink: #242a2b;
    --cc-muted: #505d5d;
    --cc-line: #cfd3cc;
    --cc-paper: #fafaf7;
    --cc-crimson: #90293e;
    --cc-display: "STIX Two Text", "Iowan Old Style", "Palatino Linotype", Georgia, "Songti SC", serif;
    --cc-ui: "Source Sans 3", -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
    font-family: var(--cc-ui);
    color: var(--cc-ink);
    background: var(--cc-paper);
}
[data-testid="stMainBlockContainer"] {
    max-width: 91rem;
    padding: clamp(2rem, 5vh, 3.5rem) clamp(1rem, 4.5vw, 4.75rem) 4rem;
}
.st-key-cc_masthead {
    border-bottom: 2px solid var(--cc-ink);
    padding: 0 0 .85rem;
}
.st-key-cc_masthead h1 {
    position: relative;
    padding: 0 0 0 1.25em;
    font: 650 clamp(2.25rem, 4vw, 3.5rem)/1.1 var(--cc-display);
    letter-spacing: -.065em;
    color: var(--cc-ink);
}
.st-key-cc_masthead h1::before, .st-key-cc_masthead h1::after {
    content: "";
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
}
.st-key-cc_masthead h1::before {
    left: 0;
    width: .96em;
    height: .96em;
    border-radius: 50%;
    background: var(--cc-crimson);
}
.st-key-cc_masthead h1::after {
    left: .17em;
    width: .62em;
    height: .62em;
    background: #fff;
    clip-path: polygon(94% 6%, 65% 64%, 6% 94%, 36% 36%);
}
.cc-connection {
    display: inline-flex;
    align-items: center;
    gap: .45rem;
    color: #355348;
    font-size: .86rem;
}
.cc-connection::before {
    content: "";
    width: .55rem;
    height: .55rem;
    border-radius: 50%;
    background: #347259;
}
.cc-source {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: .3rem 1rem;
    font-size: .93rem;
    color: var(--cc-muted);
}
.cc-source b {color: var(--cc-ink)}
.cc-source a {font-weight: 600; text-underline-offset: .18em; color: #79253a}
[data-testid="stCaptionContainer"] p {font-size: .89rem; color: var(--cc-muted); line-height: 1.5}
[data-testid="stMain"] h2, [data-testid="stMain"] h3 {
    font: 650 1.32rem/1.35 var(--cc-ui);
    padding-top: 0;
    letter-spacing: -.018em;
}
.st-key-cc_conversation, .st-key-cc_requirements {
    min-width: 0;
    border-radius: .65rem;
    background: #fff;
    padding: clamp(1.1rem, 1.9vw, 1.9rem);
}
.st-key-cc_conversation {border: 1px solid var(--cc-line)}
.st-key-cc_requirements {border: 1px solid var(--cc-line); border-top: .24rem solid var(--cc-crimson)}
.st-key-cc_requirements [data-testid="stButton"] button[kind="primary"] {
    min-height: 2.8rem;
    width: 100%;
    font-weight: 650;
}
.cc-chat-heading, .cc-turn header {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: .16rem .75rem;
}
.cc-chat-heading {justify-content: space-between}
[data-testid="stMain"] .cc-chat-heading h3 {margin: 0; padding: 0}
.cc-chat-heading small, .cc-turn small {font: 500 .84rem/1.45 var(--cc-ui); color: var(--cc-muted)}
.st-key-cc_greeting {
    padding: clamp(1rem, 2.4vw, 2.2rem) clamp(.9rem, 1.9vw, 1.65rem);
    border-left: .2rem solid #b77280;
    background: #f8f3f3;
}
.st-key-cc_greeting [data-testid="stMarkdownContainer"] p {
    max-width: 37ch;
    font: 550 clamp(1.2rem, 1.55vw, 1.53rem)/1.5 var(--cc-display);
    color: #392c30;
}
.cc-messages {
    display: grid;
    gap: .7rem;
    max-height: min(48vh, 25rem);
    overflow: auto;
    padding: .12rem .35rem .12rem 0;
}
.cc-turn {
    max-width: min(92%, 68ch);
    padding: .7rem .9rem;
    border-radius: .55rem;
    font: 1rem/1.55 var(--cc-ui);
    overflow-wrap: anywhere;
    white-space: pre-wrap;
}
.cc-turn.user {justify-self: end; background: #eaf0f1; color: #20373b; border-bottom-right-radius: .12rem}
.cc-turn.assistant {justify-self: start; background: #f7f3f2; border-bottom-left-radius: .12rem; color: #322a2b}
.cc-turn header {margin-bottom: .14rem; white-space: normal}
.cc-turn strong {font-size: .8rem; color: var(--cc-muted)}
.cc-facts {
    display: grid;
    grid-template-columns: fit-content(48%) minmax(0, 1fr);
    gap: .3rem 1rem;
    margin: .2rem 0 .4rem;
    padding: .8rem 0;
    border-block: 1px solid var(--cc-line);
    color: var(--cc-ink);
}
.cc-facts dt {color: var(--cc-muted); overflow-wrap: anywhere}
.cc-facts dd {margin: 0; font-weight: 650; overflow-wrap: anywhere; font-variant-numeric: tabular-nums}
[data-testid="stMain"] :is(button, a, summary, textarea, input):focus-visible {
    outline: 3px solid #34717c;
    outline-offset: 2px;
}
@media (max-width: 700px) {
    [data-testid="stMainBlockContainer"] {padding: 1.3rem .95rem 3rem}
    .st-key-cc_masthead {padding-bottom: .65rem}
    .cc-source {gap: .25rem .65rem}
    .st-key-cc_conversation, .st-key-cc_requirements {padding: 1rem}
    .cc-turn {max-width: 96%}
}
@media (forced-colors: active) {
    .st-key-cc_masthead h1::before, .st-key-cc_masthead h1::after {display: none}
    .st-key-cc_masthead h1 {padding-left: 0}
    .cc-turn {border: 1px solid CanvasText}
}
</style>
"""
