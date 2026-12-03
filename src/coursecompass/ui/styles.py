"""Presentation shared by the conversation, settings, and requirement review."""

from coursecompass.ui.palette import PALETTE_CSS

APP_CSS = "<style>" + PALETTE_CSS + """
:root {
    --cc-display: "STIX Two Text", "Iowan Old Style", Georgia, "Songti SC", serif;
    --cc-ui: "Source Sans 3", -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
}
.stApp, [data-testid="stAppViewContainer"] {
    font-family: var(--cc-ui);
    color: var(--gray-12);
    background: var(--gray-1);
}
/* The minimal toolbar leaves an empty fixed header over the first 60px. */
[data-testid="stHeader"]:empty {display: none}
[data-testid="stHeader"] {background: transparent; pointer-events: none}
[data-testid="stToolbar"] :is(button, a, input, [tabindex]) {pointer-events: auto}
[data-testid="stMainBlockContainer"] {
    max-width: 88rem;
    padding: clamp(2.75rem, 6vh, 4rem) clamp(1rem, 4.8vw, 4.5rem) 4rem;
}
:is([data-testid="stMain"], [role="dialog"]) :is(p, input, textarea, button, summary, dl, li, h2, h3, h4, h5, h6),
[role="listbox"] [role="option"] {
    font-size: var(--type-body);
    line-height: 1.5;
}
:is([data-testid="stMain"], [role="dialog"]) :is(h2, h3, h4, h5, h6) {
    padding: 0;
    font-family: var(--cc-ui);
    font-weight: 650;
    line-height: 1.5;
    letter-spacing: -.012em;
}
.st-key-cc_masthead {
    align-items: center;
    padding-bottom: .35rem;
}
.st-key-cc_masthead h1 {
    position: relative;
    margin: 0;
    padding: 0 0 0 1.2em;
    font: 700 var(--type-title)/1.25 var(--cc-display);
    letter-spacing: -.045em;
}
.st-key-cc_masthead h1::before, .st-key-cc_masthead h1::after {
    content: "";
    position: absolute;
    left: 0;
    top: 50%;
    width: .94em;
    height: .94em;
    transform: translateY(-52%);
}
.st-key-cc_masthead h1::before {
    background: var(--ruby-9);
    clip-path: polygon(96% 3%, 62% 64%, 4% 96%);
}
.st-key-cc_masthead h1::after {
    background: var(--ruby-7);
    clip-path: polygon(96% 3%, 40% 38%, 4% 96%);
}
.cc-connection {
    display: inline-flex;
    align-items: center;
    gap: .4rem;
    font-size: var(--type-meta);
    font-weight: 550;
    color: var(--jade-12);
}
.cc-connection::before {
    content: "";
    width: .45rem;
    height: .45rem;
    background: var(--jade-9);
    border-radius: 50%;
}
.cc-term-cover {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    position: relative;
    isolation: isolate;
    overflow: hidden;
    background: var(--ruby-12);
    color: var(--ruby-1);
}
.cc-term-info {min-width: 0}
.cc-term-cover .cc-term-info {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: flex-start;
    padding: 1.25rem clamp(1rem, 2.4vw, 2rem);
    min-height: 9.25rem;
}
[data-testid="stMain"] .cc-term-cover h2 {
    color: var(--ruby-1);
    font: 650 var(--type-title)/1.2 var(--cc-display);
    letter-spacing: -.02em;
    margin: 0;
}
.cc-term-meta {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    column-gap: .85rem;
    row-gap: .15rem;
    font-size: var(--type-meta);
    line-height: 1.5;
    font-variant-numeric: tabular-nums;
}
.cc-term-cover .cc-term-meta {color: var(--ruby-5); margin-top: .3rem}
[data-testid="stMain"] .cc-term-cover a {
    color: var(--ruby-2);
    font-size: var(--type-meta);
    text-decoration-color: var(--ruby-8);
    text-underline-offset: .24em;
    margin-top: .8rem;
}
[data-testid="stMain"] .cc-term-cover a:focus-visible {
    outline: var(--hairline) solid var(--ruby-2);
    background: var(--ruby-12);
}
.cc-campus {
    position: absolute;
    width: 50%;
    height: 100%;
    inset-inline-end: 0;
    top: 0;
    object-fit: cover;
    object-position: 59% 41%;
}
.cc-term-strip {
    border-block: var(--hairline) solid var(--gray-6);
    padding-block: .6rem;
}
.cc-term-strip .cc-term-info {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: .25rem 1rem;
}
[data-testid="stMain"] .cc-term-strip h2 {
    font: 650 var(--type-body)/1.4 var(--cc-display);
    margin: 0;
    color: var(--gray-12);
}
.cc-term-strip .cc-term-meta {color: var(--gray-11)}
.cc-term-strip a {font-size: var(--type-meta); margin-inline-start: auto}
:is([data-testid="stMain"], [role="dialog"]) a {color: var(--ruby-11); text-underline-offset: .18em}
:is([data-testid="stMain"], [role="dialog"]) [data-testid="stCaptionContainer"] p,
:is([data-testid="stMain"], [role="dialog"]) [data-testid="stWidgetLabel"] p {
    font-size: var(--type-meta);
    line-height: 1.5;
    color: var(--gray-11);
}
:is([data-testid="stMain"], [role="dialog"]) [data-testid="stWidgetLabel"] p {font-weight: 600}
/* The conversation is the writing surface. Preferences form a quieter side column. */
[data-testid="stMain"] .st-key-cc_conversation,
[data-testid="stMain"] .st-key-cc_requirements {
    min-width: 0;
    border: 0;
    border-radius: 0;
}
[data-testid="stMain"] .st-key-cc_conversation {
    padding: 1.125rem clamp(0rem, 1.2vw, 1rem) .5rem 0;
}
[data-testid="stMain"] .st-key-cc_requirements {
    padding: 1.125rem clamp(1rem, 1.8vw, 1.75rem) 1.4rem;
    background: var(--gray-3);
    gap: .7rem;
}
[data-testid="stMain"] .st-key-cc_requirements h3 {
    line-height: 1.875rem;
    letter-spacing: -.018em;
}
.cc-chat-heading, .cc-turn header {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: .15rem .75rem;
}
.cc-chat-heading {justify-content: space-between}
[data-testid="stMain"] .cc-chat-heading h3 {
    margin: 0;
    font: 600 var(--type-title)/1.25 var(--cc-display);
    letter-spacing: -.035em;
}
.cc-chat-heading small, .cc-turn small, .cc-turn strong {
    font: 550 var(--type-meta)/1.5 var(--cc-ui);
    color: var(--gray-11);
}
.cc-messages {
    display: grid;
    gap: .875rem;
    max-height: min(52vh, 29rem);
    overflow: auto;
    scrollbar-color: var(--gray-7) var(--gray-2);
}
.cc-turn {
    max-width: min(92%, 68ch);
    font: var(--type-body)/1.5 var(--cc-ui);
    color: var(--gray-12);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
.cc-turn.user {
    justify-self: end;
    padding: .75rem 1rem;
    border-radius: var(--radius);
    background: var(--gray-3);
}
.cc-turn.assistant {justify-self: start; padding: .35rem 0}
.cc-turn.assistant header strong {color: var(--ruby-11)}
.cc-turn header {margin-bottom: .125rem; white-space: normal}
.cc-facts {
    display: grid;
    grid-template-columns: fit-content(46%) minmax(0, 1fr);
    align-items: baseline;
    gap: .35rem 1rem;
    margin: 0;
    padding: 0;
}
.cc-facts dt {color: var(--gray-11); font-size: var(--type-meta); overflow-wrap: anywhere}
.cc-facts dd {margin: 0; font-weight: 600; overflow-wrap: anywhere; font-variant-numeric: tabular-nums}
.st-key-cc_requirements .st-key-confirm_profile,
.st-key-cc_requirements .st-key-confirm_profile button {width: 100%}

/* Style the actual React Aria field group, including its expanded and focused states. */
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
    [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] :where([data-rac][role="group"]),
    [data-testid="stMultiSelect"] :where([data-rac][role="group"]), [data-testid="stChatInput"] > div) {
    background: var(--gray-2);
    border: var(--hairline) solid var(--gray-7);
    border-radius: var(--radius);
    box-shadow: none;
}
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
    [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] :where([data-rac][role="group"]),
    [data-testid="stMultiSelect"] :where([data-rac][role="group"]), [data-testid="stChatInput"] > div):hover {
    border-color: var(--gray-8);
}
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
    [data-testid="stTextAreaRootElement"], [data-testid="stSelectbox"] :where([data-rac][role="group"]),
    [data-testid="stMultiSelect"] :where([data-rac][role="group"]), [data-testid="stChatInput"] > div):focus-within {
    border-color: var(--ruby-8);
    outline: var(--hairline) solid var(--ruby-11);
}
[data-testid="stMain"] :is(input, textarea) {
    background: transparent;
    color: var(--gray-12);
    caret-color: var(--ruby-11);
}
[data-testid="stMain"] :is(input, textarea)::placeholder {color: var(--gray-11); opacity: 1}
[data-testid="stMain"] :is(input, textarea):focus-visible {outline: none}
[data-testid="stMultiSelectTagsContainer"] [role="group"] > span {
    background: var(--gray-4);
    color: var(--gray-12);
    font-size: var(--type-meta);
    border-radius: var(--radius-inner);
}
[data-testid="stMultiSelectTagsContainer"] button {color: var(--gray-11); background: transparent}
:is([data-testid="stMain"], [role="dialog"]) [data-testid^="stBaseButton-"] {
    background: var(--gray-2);
    color: var(--gray-12);
    border: var(--hairline) solid var(--gray-7);
    border-radius: var(--radius-inner);
    box-shadow: none;
    font-weight: 550;
}
:is([data-testid="stMain"], [role="dialog"]) [data-testid^="stBaseButton-"]:hover:not(:disabled) {
    background: var(--gray-4);
    border-color: var(--gray-8);
}
:is([data-testid="stMain"], [role="dialog"]) [data-testid^="stBaseButton-"]:active:not(:disabled) {background: var(--gray-5)}
/* The high-contrast ruby action keeps a 16px label readable on the solid fill. */
:is([data-testid="stMain"], [role="dialog"]) button[data-testid="stBaseButton-primary"]:not(:disabled) {
    background: var(--ruby-11); color: var(--gray-1); border-color: var(--ruby-11);
}
:is([data-testid="stMain"], [role="dialog"]) button[data-testid="stBaseButton-primary"]:hover:not(:disabled) {
    background: var(--ruby-12); border-color: var(--ruby-12);
}
:is([data-testid="stMain"], [role="dialog"]) button[data-testid^="stBaseButton-"]:disabled {
    background: var(--gray-3); color: var(--gray-11); border-color: var(--gray-6); opacity: 1;
}
[data-testid="stMain"] [data-testid="stExpander"] details,
:is([data-testid="stMain"], [role="dialog"]) [data-testid="stAlertContainer"] {
    border: var(--hairline) solid var(--gray-6);
    border-radius: var(--radius);
    box-shadow: none;
}
[data-testid="stMain"] [data-testid="stExpander"] details {background: var(--gray-2)}
[data-testid="stMain"] [data-testid="stExpander"] summary {
    font-weight: 550;
    color: var(--gray-12);
    border-radius: inherit;
}
[data-testid="stMain"] [data-testid="stExpander"] summary:hover {background: var(--gray-4)}
[data-testid="stMain"] [data-testid="stExpander"] details[open] > summary {border-radius: var(--radius) var(--radius) 0 0}
[data-testid="stMain"] [data-testid="stExpanderDetails"] {border-top: var(--hairline) solid var(--gray-6)}
/* Native controls share the same palette, including disabled and selected states. */
[data-testid="stMain"] [data-testid="stVerticalBlock"] {border-width: var(--hairline)}
[data-testid="stSkipToContent"] {color: var(--ruby-11); background: var(--gray-1)}
[data-testid="stSelectboxIcon"], [data-testid="stNumberInputIcon"], [data-testid="stTextInputIcon"],
[data-testid="stMain"] [data-rac][role="group"] > div:has([data-testid="stSelectboxIcon"]),
[data-testid="stMain"] [data-rac][role="group"] > button,
[data-testid="stMain"] [data-testid^="stNumberInputStep"] {color: var(--gray-11)}
[data-testid="stMain"] [data-testid="stExpander"] details[open] > summary {background: var(--gray-3)}
[data-testid="stMain"] [data-testid="stExpander"] details[open] > summary:hover {background: var(--gray-4)}
[data-testid="stRadioOption"] > div > div:first-child {
    border: var(--hairline) solid var(--gray-7);
    background: var(--gray-2);
    box-shadow: none;
}
[data-testid="stRadioOption"][data-selected] > div > div:first-child {
    border-color: var(--ruby-9);
    background: var(--ruby-9);
}
[data-testid="stRadioOption"][data-selected] > div > div:first-child > div {background: var(--ruby-1)}
[data-testid="stRadioOption"][data-focus-visible] > div > div:first-child {
    outline: var(--hairline) solid var(--ruby-11);
    outline-offset: 2px;
}

[data-testid="stSelectboxVirtualDropdown"], [data-testid="stMultiSelectDropdown"],
[data-rac][data-placement][class*="Popover"], [data-rac][role="listbox"] {
    color: var(--gray-12);
    background: var(--gray-1);
    box-shadow: none;
}
[data-rac][data-placement][class*="Popover"], [data-testid="stSelectboxVirtualDropdown"], [data-testid="stMultiSelectDropdown"] {
    border: var(--hairline) solid var(--gray-7);
    border-radius: var(--radius);
}
[role="option"] [data-item-hl] {background: transparent; color: inherit; border-radius: var(--radius-inner)}
[role="option"] {font-size: var(--type-body); color: var(--gray-12)}
[role="option"]:is(:hover, [data-focused]) {background: var(--gray-4)}
[role="option"][aria-selected="true"] {background: var(--ruby-5); color: var(--ruby-12)}
:is([data-testid="stMain"], [role="dialog"]) :is(button, summary, a):focus-visible, [role="option"]:focus-visible {
    outline: var(--hairline) solid var(--ruby-11);
    outline-offset: 2px;
    background-color: var(--ruby-3);
}
:is([data-testid="stMain"], [role="dialog"]) *, [data-rac][data-placement] *, [role="listbox"] * {
    transition: none !important;
    scroll-behavior: auto;
}
/* React Aria mounts confirmation dialogs outside the main application tree. */
[data-testid="stDialog"] {
    background: var(--gray-a9);
    animation: none;
}
[data-testid="stDialog"] > div:has(> [role="dialog"]) {
    max-width: calc(100vw - 2rem);
    border: var(--hairline) solid var(--gray-7);
    border-radius: var(--radius);
    box-shadow: none;
    background: var(--gray-1);
    animation: none;
}
[data-testid="stDialog"] [role="dialog"] {
    color: var(--gray-12);
    font: var(--type-body)/1.5 var(--cc-ui);
    max-height: calc(100dvh - 2rem);
    overflow-y: auto;
}
[data-testid="stDialog"] [slot="title"] {
    font: 650 var(--type-body)/1.5 var(--cc-ui);
    padding: 1rem 3rem .25rem 1.25rem;
}
[data-testid="stDialog"] [slot="title"] + div {padding: .5rem 1.25rem 1.25rem}
[data-testid="stDialog"] button[aria-label="Close"] {
    top: .65rem;
    right: .65rem;
    width: 2rem;
    height: 2rem;
    color: var(--gray-11);
    border-radius: var(--radius-inner);
    box-shadow: none;
}
[data-testid="stDialog"] button[aria-label="Close"]:hover {background: var(--gray-4); color: var(--gray-12)}
.cc-completion-hint {
    display: block;
    text-align: end;
    min-height: 1.25rem;
    padding: .25rem .125rem 0;
    font: 400 var(--type-meta)/1.4 var(--cc-ui);
    color: var(--gray-11);
    visibility: hidden;
}
.cc-completion-hint.offered {visibility: visible}
.cc-completion-hint kbd {
    background: var(--gray-2);
    color: var(--gray-12);
    border: var(--hairline) solid var(--gray-7);
    border-radius: var(--radius-inner);
    padding: 0 .25em;
    font: inherit;
}
/* Give the empty draft room for a full request. A follow-up needs only a short composer. */
[data-testid="stMain"] .st-key-cc_conversation [data-testid="stChatInput"] > div {
    background: var(--ruby-2);
    border-color: var(--ruby-7);
    padding: .375rem;
}
[data-testid="stMain"] .st-key-cc_conversation [data-testid="stChatInput"] > div:hover {border-color: var(--ruby-8)}
[data-testid="stMain"] .st-key-cc_conversation [data-testid="stChatInput"] > div:focus-within {border-color: var(--ruby-11)}
[data-testid="stMain"] .st-key-cc_conversation:not(:has(.cc-messages)) [data-testid="stChatInput"] textarea {
    min-height: 6.5rem;
    font: 400 var(--type-title)/1.35 var(--cc-display);
    letter-spacing: -.012em;
}
[data-testid="stMain"] .st-key-cc_conversation:not(:has(.cc-messages)) [data-testid="stChatInput"] textarea::placeholder {color: var(--gray-11)}
[data-testid="stMain"] .st-key-cc_conversation [data-testid="stChatInputSubmitButton"] {
    min-height: 2.25rem;
    min-width: 2.25rem;
    border-radius: var(--radius-inner);
    background: var(--ruby-11);
    color: var(--gray-1);
}
[data-testid="stMain"] .st-key-cc_conversation [data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {background: var(--ruby-12)}
[data-testid="stMain"] .st-key-cc_conversation [data-testid="stChatInputSubmitButton"]:disabled {
    background: var(--ruby-3);
    color: var(--ruby-11);
}
[data-testid="stMain"] .st-key-cc_requirements :is([data-testid="stTextInputRootElement"],
    [data-testid="stNumberInputContainer"], [data-testid="stMultiSelect"] [data-rac][role="group"],
    [data-testid="stSelectbox"] [data-rac][role="group"]) {background: var(--gray-1)}
[data-testid="stMain"] .st-key-cc_requirements [data-testid="stExpander"] details {background: var(--gray-2)}
[data-testid="stMain"] .st-key-cc_requirements .st-key-confirm_profile button {min-height: 2.7rem}
[data-testid="stMain"] .st-key-cc_requirements .st-key-confirm_profile button:disabled {
    background: var(--gray-5);
    color: var(--gray-11);
}
/* Keep the term's secondary controls compact until someone opens them. */
[data-testid="stMain"] .st-key-source_settings details:not([open]) {
    border: 0;
    background: transparent;
}
[data-testid="stMain"] .st-key-source_settings details:not([open]) > summary {
    width: fit-content;
    max-width: 100%;
    min-height: 2.25rem;
    padding: .25rem .5rem .25rem 0;
}
[data-testid="stMain"] .st-key-source_settings details:not([open]) > summary p {font-size: var(--type-meta)}
[data-testid="stMain"] .st-key-source_settings details:not([open]) > summary:hover {
    background: transparent;
    color: var(--ruby-11);
    text-decoration: underline;
    text-underline-offset: .18em;
}
@media (max-width: 700px) {
    [data-testid="stMainBlockContainer"] {padding: 2rem 1rem 3rem}
    .st-key-cc_masthead {padding-bottom: .65rem; row-gap: .4rem}
    .cc-term-cover {grid-template-columns: minmax(0, 62fr) minmax(0, 38fr)}
    .cc-campus {width: 38%}
    .cc-term-cover .cc-term-info {min-height: 7.75rem; padding: .85rem 1rem}
    .cc-term-cover .cc-term-meta {column-gap: .55rem}
    .cc-term-strip a {margin-inline-start: 0}
    [data-testid="stMain"] .st-key-cc_conversation {padding: .5rem 0}
    [data-testid="stMain"] .st-key-cc_requirements {padding: 1rem}
    [data-testid="stMain"] .st-key-cc_conversation:not(:has(.cc-messages)) [data-testid="stChatInput"] textarea {
        min-height: 4.5rem;
        font: 400 var(--type-body)/1.5 var(--cc-ui);
    }
    .cc-turn {max-width: 96%}
}
/* Keep the two bounds of one credit range together on common phone widths. */
@media (min-width: 375px) and (max-width: 700px) {
    .st-key-cc_requirements > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"]:has(input[type="number"]) {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: .75rem;
    }
    .st-key-cc_requirements > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"]:has(input[type="number"]) > [data-testid="stColumn"] {
        width: auto;
        min-width: 0;
    }
}
@media (forced-colors: active) {
    .st-key-cc_masthead h1::before, .st-key-cc_masthead h1::after {display: none}
    .st-key-cc_masthead h1 {padding-left: 0}
    :focus-visible {outline: auto}
}
</style>
"""
