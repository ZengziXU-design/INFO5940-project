"""Accept the opening example into the native chat draft without submitting it."""

import streamlit as st

JAVASCRIPT = r"""
export default function({parentElement, data}) {
    const composer = parentElement.closest('.st-key-cc_composer');
    const hint = parentElement.querySelector('.cc-completion-hint');
    const selector = '[data-testid="stChatInput"] textarea';
    if (!composer || !hint) return;

    hint.querySelector('span').textContent = data.label;
    let composing = false;
    let dismissed = false;
    let described = null;
    const events = new AbortController();

    function update() {
        const input = composer.querySelector(selector);
        const offered = input && !input.disabled && input.placeholder === data.placeholder
            && input.value === '' && !dismissed && !composing;
        hint.classList.toggle('offered', Boolean(offered && document.activeElement === input));
        if (described && (described !== input || !offered)) {
            const rest = (described.getAttribute('aria-describedby') || '').split(/\s+/)
                .filter(id => id && id !== hint.id);
            if (rest.length) described.setAttribute('aria-describedby', rest.join(' '));
            else described.removeAttribute('aria-describedby');
            described = null;
        }
        if (offered && !described) {
            input.setAttribute('aria-describedby', [input.getAttribute('aria-describedby'), hint.id]
                .filter(Boolean).join(' '));
            described = input;
        }
        return offered;
    }

    function listen(type, callback) {
        composer.addEventListener(type, callback, {capture: true, signal: events.signal});
    }
    listen('focusin', () => { dismissed = false; update(); });
    listen('focusout', () => hint.classList.remove('offered'));
    listen('input', update);
    listen('compositionstart', () => { composing = true; update(); });
    listen('compositionend', () => { composing = false; update(); });
    listen('keydown', event => {
        const input = event.target;
        if (!input.matches(selector) || event.defaultPrevented || event.isComposing || event.keyCode === 229
            || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || !update()) return;
        if (event.key === 'Escape') {
            dismissed = true;
            update();
            return;
        }
        if (event.key !== 'Tab' || event.repeat) return;
        event.preventDefault();
        // Notify React through the same input event as a user's edit.
        const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
        setter.call(input, data.suggestion);
        input.setSelectionRange(data.suggestion.length, data.suggestion.length);
        input.dispatchEvent(new Event('input', {bubbles: true}));
    });
    update();
    return () => {
        events.abort();
        dismissed = true;
        update();
    };
}
"""


def show_completion(suggestion, placeholder, label):
    shortcut = st.components.v2.component(
        "planning_example_shortcut",
        html='<small id="cc-completion-help" class="cc-completion-hint"><kbd>Tab</kbd> <span></span></small>',
        js=JAVASCRIPT,
        isolate_styles=False,
    )
    shortcut(data={"suggestion": suggestion, "placeholder": placeholder, "label": label}, key="example_shortcut")
