// Minimal DOM for testing the pinned view's rendering logic in Node.js.
// There are no layout, pixel or browser claims in this check.
const nodes = new Map();
function makeElement() {
  const node = {
    hidden: false, value: '8', checked: false, textContent: '', open: false,
    dataset: {}, style: {}, children: [], options: [], attributes: {},
    add(option) {
      this.options.push(option);
      if (this.options.length === 1) this.value = option.value;
    },
    append(...children) {
      this.children.push(...children);
      this.textContent += children.map(c => typeof c === 'string' ? c : c.textContent).join('');
    },
    replaceChildren() { this.children = []; this.textContent = ''; },
    setAttribute(key, value) { this.attributes[key] = value; },
    focus() {}, click() { if (!this.disabled) this.onclick(); },
    showModal() { this.open = true; }, close() { this.open = false; },
    dispatchEvent(evt) { this['on'+evt.type](); }
  };
  return node;
}
function Option(label, value) { return {...makeElement(), textContent: label, value}; }
const document = {
  addEventListener() {}, createElement: makeElement,
  querySelector(q) {
    if (!nodes.has(q)) nodes.set(q, makeElement());
    return nodes.get(q);
  }
};
const window = {addEventListener(){}};
document.querySelector('#show').checked = true;
document.querySelector('#preview').dataset.view = 'lcd';
document.querySelector('#aperture').value = '8';
