// What a person sees of a page left open: its address, title, visible text and the state of each form control, those in
// frames of its own origin and in open shadow roots included; and whether a form has the class was-validated, which
// some Bootstrap pages set on a submit. testbed.py's saved() evaluates it in the page.
(() => {
  const NATIVE = 'input:not([type=hidden], [type=submit], [type=button], [type=reset], [type=image]), select, textarea';
  const CONTROLS = NATIVE + ', button:is([aria-pressed], [aria-haspopup=listbox]), '
    + '[contenteditable]:not([contenteditable=false]), '
    + ['checkbox', 'combobox', 'radio', 'searchbox', 'slider', 'spinbutton', 'switch', 'textbox']
      .map(role => `[role=${role}]:not([contenteditable=false])`).join(', ');
  const words = nodes => nodes.map(node => node.innerText ?? '').join(' ').replace(/\s+/g, ' ').trim();
  const named = element => {
    const ids = (element.getAttribute('aria-labelledby') ?? '').split(/\s+/).filter(Boolean);
    const labels = ids.map(id => element.getRootNode().getElementById(id)).filter(Boolean);
    return words(labels) || element.getAttribute('aria-label') || '';
  };

  const roots = [];
  const enter = root => {
    roots.push(root);
    for (const each of root.querySelectorAll('*')) {
      if (each.shadowRoot) enter(each.shadowRoot);
      // The innerText of a hidden frame's page is its whole text, scripts included.
      else if (each.contentDocument?.body && each.checkVisibility()) enter(each.contentDocument);
    }
  };
  enter(document);

  const aloneBefore = (element, control) => {
    const labels = [element, ...element.querySelectorAll('label')];
    return element.checkVisibility() && !labels.some(each => each.control && each.control !== control)
      && !element.matches(CONTROLS) && !element.querySelector(CONTROLS);
  };
  // A list may draw its choice as text before its field, as react-select does: that text is then the question.
  const question = control => {
    const group = control.closest('fieldset, [role=group], [role=radiogroup]');
    const legend = group && (words([...group.querySelectorAll(':scope > legend')]) || named(group));
    if (legend) return legend;
    for (let at = control; at; at = at.parentElement)
      for (let before = at.previousElementSibling; before; before = before.previousElementSibling)
        if (aloneBefore(before, control) && words([before])) return words([before]);
    return '';
  };
  // A page may keep the choice in its own code, draw it as a box round a hidden input, and undo the browser's tick of
  // that input: the page then sends what the box says, and the input's `checked` can be an earlier choice.
  const ticked = control => {
    const holder = !['checkbox', 'radio'].includes(control.type) ? control
      : control.parentElement?.closest(':is([role=checkbox], [role=radio], [role=switch])[aria-checked]');
    if (!holder) return control.checked;
    const said = holder.getAttribute('aria-checked') ?? holder.getAttribute('aria-pressed');
    return said === null ? null : said === 'true';
  };
  const state = control => ({
    label: named(control) || words([...control.labels ?? []]) || control.placeholder
      || (control.matches('button, [aria-checked]') ? words([control]) : ''),
    question: question(control),
    id: control.id,
    name: control.getAttribute('name') ?? '',
    placeholder: control.placeholder ?? '',
    kind: control.getAttribute('role') ?? control.type ?? 'textbox',
    value: control.files ? '' : control.value || control.getAttribute('aria-valuetext')
      || control.getAttribute('aria-valuenow') || (control.matches(NATIVE) ? '' : words([control])),
    ticked: ticked(control),
    options: control.selectedOptions ? [...control.selectedOptions].map(option => option.label) : null,
    files: control.files ? [...control.files].map(file => file.name) : null,
    disabled: control.matches(':disabled, [aria-disabled=true]'),
  });
  // A page may draw a button, a label or a menu of its own in place of a file field or a tick box that it hides.
  const seen = control => control.checkVisibility() || control.type === 'file'
    || control.checked && control.closest('fieldset')?.checkVisibility()
    || [...control.labels ?? []].some(label => label.checkVisibility());

  return {
    url: location.href,
    title: document.title,
    validated: roots.some(root => root.querySelector('form.was-validated') !== null),
    text: roots.map(root => root.body ? root.body.innerText
      // A hidden element's innerText is its whole text: a style element's, its CSS.
      : [...root.children].filter(each => each.checkVisibility()).map(each => each.innerText ?? '').join('\n'))
      .join('\n'),
    controls: roots.flatMap(root => [...root.querySelectorAll(CONTROLS)])
      .filter(control => seen(control) && (control.matches(NATIVE) || !control.querySelector(NATIVE))).map(state),
  };
})()
